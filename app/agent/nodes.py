from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import SystemMessage, HumanMessage

from app.state import AgentState
from app.tools.sql_tool import run_sql, schema_description
from app.tools.doc_tool import search_docs
from app.prompts import SYSTEM_PROMPT, ANSWER_PROMPT

SQL_KEYWORDS = {
    "order", "customer", "product", "ticket", "revenue", "sales",
    "column", "columns", "schema", "table", "tables", "field", "fields",
}

SCHEMA_PHRASES = {
    "how many columns",
    "number of columns",
    "column names",
    "what columns",
    "which columns",
    "show columns",
    "list columns",
    "describe table",
    "table schema",
    "database schema",
    "schema",
}


def route_question(state: AgentState):
    q = state["question"].lower()
    if any(w in q for w in SQL_KEYWORDS):
        return "sql"
    if any(phrase in q for phrase in SCHEMA_PHRASES):
        return "sql"
    return "docs"


def _content_text(content) -> str:
    """Normalize LangChain message content to plain text."""
    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                parts.append(str(item.get("text") or item.get("content") or item))
            else:
                parts.append(str(item))
        return "\n".join(parts)

    return str(content)


def _clean_sql(text) -> str:
    """Remove model-added Markdown fences and a trailing semicolon."""
    sql = _content_text(text).strip()

    if sql.startswith("```"):
        lines = sql.splitlines()
        first = lines[0].strip().lower()
        if first in {"```", "```sql", "```sqlite", "```sqlite3"}:
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        sql = "\n".join(lines).strip()

    return sql.rstrip(";").strip()


def _is_schema_question(question: str) -> bool:
    q = question.lower()
    return any(phrase in q for phrase in SCHEMA_PHRASES)


def run_sql_node(state: AgentState, llm: BaseChatModel):
    question = state["question"]
    schema = schema_description()

    # Schema questions can be answered directly from SQLite metadata.
    if _is_schema_question(question):
        return {
            "sql_result": schema,
            "citations": ["SQL schema"]
        }

    # For starter we let the LLM generate the SQL, but give it the real schema.
    prompt = f"""Generate a single safe SELECT SQL query for this question.
Only use these tables and columns:
{schema}

Only use tables: orders, customers, products, support_tickets.
Only use columns listed in the schema above. Do not invent tables or columns.
Return ONLY the SQL, nothing else. No Markdown fences. No explanation.
If the schema is insufficient, return NO_SQL.
Question: {question}"""

    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        sql = _clean_sql(response.content)
    except Exception as e:
        return {
            "sql_result": f"SQL unavailable: language-model SQL generation failed: {type(e).__name__}",
            "citations": ["SQL generation failed"]
        }

    if sql.upper() == "NO_SQL":
        return {
            "sql_result": "No SQL query could be generated from the available schema.",
            "citations": ["SQL schema"]
        }

    result = run_sql(sql)
    return {
        "sql_result": result,
        "citations": [f"SQL: {sql}"]
    }


def run_docs_node(state: AgentState):
    try:
        docs = search_docs(state["question"])
    except Exception:
        docs = ["Document retrieval failed."]

    return {
        "doc_results": docs,
        "citations": [d.split("\n")[0] for d in docs]
    }


def generate_answer(state: AgentState, llm: BaseChatModel):
    prompt = ANSWER_PROMPT.format(
        question=state["question"],
        sql_result=state.get("sql_result") or "None",
        doc_results="\n\n".join(state.get("doc_results") or ["None"])
    )

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=prompt)
    ]

    try:
        response = llm.invoke(messages)
        answer = _content_text(response.content)
    except Exception as e:
        answer = (
            "I couldn't generate a final answer because the language-model provider "
            f"returned an error ({type(e).__name__}). Retrieved SQL/document context "
            "was not sufficient to answer without the final generation step."
        )

    return {
        "answer": answer,
        "needs_clarification": "don't have enough" in answer.lower()
    }
