# queryGuard code and call-flow walkthrough

This document describes how the application currently starts, chooses a
retrieval path, reads SQLite, and creates an answer.

## Database diagnosis

The application uses SQLite, not a separate database server. Its database path
is fixed in `app/config.py` as `data/sample.db` relative to the project root.
The SQL tool opens that file in read-only mode.

The current Compose configuration mounts the host's `./data` directory at
`/app/data` in the container. Therefore, when running with Compose, keep or
create the database on the host at `data/sample.db`; the container reads that
same file through the mount. Creating a database only in the container's
unmounted filesystem is not persistent and is not the Compose data location.

The current local `data/sample.db` was checked using the application's SQL
functions. It contains the expected tables (`customers`, `orders`, `products`,
and `support_tickets`), and a read-only query returned three orders. This
confirms that the local Python application can access the host database. Docker
was not available in the environment during this check, so the running
container and its mount could not be verified.

Some important behavior to know:

- The app does not open the database during Streamlit startup. It connects only
  when the question router sends a question to the SQL branch.
- The router in `app/agent/nodes.py` uses a small list of words and phrases.
  Questions without a matching SQL/database keyword go to document search
  instead. For example, "show me all orders" is likely to use SQL, while a
  vague question such as "what happened recently?" may use documents.
- If `data/sample.db` is missing, `ensure_database()` creates the sample
  database. If the file exists already, it is not repaired or reseeded. An
  existing empty database or a different SQLite file under that name will
  therefore remain unchanged and may not have the expected tables.
- `DB_PATH` is currently hard-coded; there is no `.env` setting to select a
  different database filename.
- Only the configured four tables are permitted by the SQL tool.

For Compose, check the resolved mount and container state with:

```sh
docker compose ps
docker compose exec queryguard ls -l /app/data/sample.db
```

To see whether the file contains the expected tables on the host:

```sh
python -c 'import sqlite3; c=sqlite3.connect("file:data/sample.db?mode=ro", uri=True); print(c.execute("select name from sqlite_master where type=\"table\" order by name").fetchall()); c.close()'
```

If you replace the sample data with a real database, put a valid SQLite file at
`data/sample.db` and ensure it has the expected table names and columns. Do not
delete or overwrite an existing database just to trigger sample creation;
creation only runs when the file is absent.

## Startup and wiring

The main startup and request path is:

```text
Containerfile / local Streamlit command
  -> app/main.py
     -> app/config.py                 load environment and paths
     -> init_docs()                   load/index Markdown documents
     -> build_graph(provider)         create LLM and compile graph
        -> app/providers.py           select chat model client

User submits a question in the Streamlit chat
  -> graph.invoke(...)
     -> route_question                select "sql" or "docs"
        -> SQL: run_sql_node
           -> schema_description
              -> _connect_readonly
                 -> ensure_database
           -> LLM generates SQL
           -> run_sql
              -> is_safe_query
              -> _connect_readonly
        -> Docs: run_docs_node
           -> search_docs
     -> generate_answer               combine retrieved context with question
  -> display answer and citations
```

## File-by-file guide

### Application entry and configuration

- `Containerfile` builds the Python image, installs `requirements.txt`, copies
  the application, and starts Streamlit. Its startup command creates the
  sample database only if `/app/data/sample.db` is missing.
- `compose.yml` publishes Streamlit on port `8501`, passes `.env` to the
  container, and bind-mounts host `./data` at `/app/data`. This mount is what
  makes the database and documents persist outside the container.
- `.containerignore` excludes local `data/` from the image build context; the
  Compose bind mount supplies that directory at runtime.
- `app/main.py` configures the Streamlit page, reads the selected provider,
  initializes document retrieval and the graph once per provider via
  `st.cache_resource`, then renders chat history and handles new prompts.
- `app/config.py` loads `.env`, defines the supported provider names and
  environment settings, and sets `DB_PATH`, `DOCS_DIR`, the row limit, query
  timeout, and allowed table names.
- `app/providers.py` builds the chat model. `LLM_API_KEY` is required;
  OpenAI-compatible providers use `ChatOpenAI` (with the configured base URL),
  while Anthropic uses `ChatAnthropic`.

### Agent graph and request routing

- `app/agent/state.py` defines the fields carried between graph steps:
  question, SQL results, document results, answer, citations, clarification
  state, and optional error.
- `app/state.py` defines the `AgentState` shape used to compile and run the
  graph.
- `app/agent/graph.py` creates the LangGraph workflow with three nodes:
  `sql`, `docs`, and `answer`. The router selects the first node; either
  retrieval node then flows into `answer`, which ends the graph.
- `app/agent/nodes.py` contains routing and node logic:
  - `route_question()` chooses SQL when the question contains a configured
    keyword or schema phrase; otherwise it chooses documents.
  - `run_sql_node()` reads the live schema, answers schema questions directly,
    or asks the chat model to generate a single query. It removes common
    Markdown fences before sending generated SQL to `run_sql()`.
  - `run_docs_node()` calls document search and converts retrieved passages
    into citation labels.
  - `generate_answer()` gives the question and retrieval results to the model
    and returns its answer.

### Database and document tools

- `app/tools/sql_tool.py` is the SQLite access and query-guard layer:
  - `ensure_database()` creates the sample database only when the configured
    file does not exist.
  - `_connect_readonly()` opens the database with SQLite read-only mode and
    enables `query_only`.
  - `schema_description()` reads SQLite metadata and reports columns for
    allowed tables.
  - `is_safe_query()` requires a `SELECT`, rejects selected write/comment and
    multi-statement patterns, and checks referenced table names against the
    allowlist.
  - `run_sql()` validates the query, applies a maximum row limit when needed,
    executes it, and formats the result. Database/query exceptions are
    returned as `SQL Error: ...` text.
- `app/scripts/create_db.py` creates the sample SQLite schema and inserts
  example customers, products, orders, and support tickets. Inserts use
  `INSERT OR IGNORE`, and the tables use `CREATE TABLE IF NOT EXISTS`.
- `app/tools/doc_tool.py` loads Markdown files under `data/docs/`, splits them
  into chunks, and builds a BM25 retriever. If `OPENAI_API_KEY` is available,
  it also tries to build a vector retriever and combines the two. Document
  retrieval is independent of the SQL database.
- `app/prompts.py` contains the system instructions and final-answer template.

## What happens for a SQL question

1. Streamlit passes the submitted text to `graph.invoke()` with initial state.
2. `route_question()` chooses the SQL node only if it finds one of its SQL
   keywords or schema phrases.
3. `run_sql_node()` calls `schema_description()`. That call is the first point
   at which this request opens SQLite. If the file is absent, it creates the
   sample database first.
4. For a schema question, the schema description is used directly. Otherwise,
   the configured chat model is asked to generate SQL using the live schema.
5. `run_sql()` checks the generated query and table allowlist, opens SQLite
   read-only, executes it, and returns formatted rows or an error string.
6. The answer node combines those results with the original question and
   requests a user-facing response from the chat model.
7. Streamlit displays the answer and any citations returned by the graph.

## Quick troubleshooting checklist

1. Confirm the request is actually taking the SQL route. Ask a direct question
   such as "How many orders are there?" or "Show the orders table schema."
2. Confirm `data/sample.db` exists in the same project checkout that launches
   the app. In Compose, confirm host `./data` is mounted as `/app/data`.
3. Confirm the database is named `sample.db`; the current code does not read
   another filename from `.env`.
4. Confirm the file is a valid SQLite database with `orders`, `customers`,
   `products`, and `support_tickets` tables. An existing wrong/empty file is
   not automatically seeded.
5. Check the displayed SQL result for `SQL Error:` or `Schema unavailable:`.
   The database is accessed at request time, not when the app page first loads.
6. Check `.env` separately for a valid `LLM_API_KEY`: SQL requests need the
   model to generate SQL and produce the final answer, even though the SQLite
   file itself does not require credentials.
