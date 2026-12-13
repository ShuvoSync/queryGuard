# queryGuard

Operational analyst agent with guarded SQL, hybrid document search, and source citations.

## AI provider

Choose `openai`, `openrouter`, or `anthropic` in `LLM_PROVIDER`, then set `LLM_MODEL`, `LLM_API_KEY`, and `LLM_BASE_URL` in `.env` using `.env.example` as a template. OpenAI and OpenRouter use the same client; Anthropic uses its own client. Set the OpenRouter URL to `https://openrouter.ai/api/v1`. Restart the app after changing these values.

`OPENAI_API_KEY` is optional and only enables vector embeddings for document search. Without it, queryGuard uses BM25 document search and still uses the selected chat provider to answer questions. For OpenRouter, put your OpenRouter key in `LLM_API_KEY`; you do not need an OpenAI key.

## Database

On container startup, queryGuard creates the sample SQLite database if `data/sample.db` is missing. Existing databases are left untouched, and the Compose data volume keeps the database across restarts. The app reads SQL data when you ask a question; it does not need to copy database rows into documents.

For the full startup, database, and function call-flow walkthrough, see
[CODE_WALKTHROUGH.md](./CODE_WALKTHROUGH.md).
