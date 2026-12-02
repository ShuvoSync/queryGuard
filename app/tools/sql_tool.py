import re
import sqlite3
from pathlib import Path
from typing import Optional

from app.config import DB_PATH, MAX_ROWS, QUERY_TIMEOUT_SECONDS, ALLOWED_TABLES

FORBIDDEN = [
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|REPLACE|ATTACH|DETACH)\b",
    r";\s*\w",          # multiple statements
    r"--",              # comments
    r"/\*|\*/",         # block comments
]


def is_safe_query(query: str) -> tuple[bool, str]:
    q = query.strip().upper()

    if not q.startswith("SELECT"):
        return False, "Only SELECT queries are allowed."

    for pattern in FORBIDDEN:
        if re.search(pattern, query, re.IGNORECASE):
            return False, f"Forbidden pattern detected: {pattern}"

    # Check tables
    tables = re.findall(r"\bFROM\s+(\w+)|\bJOIN\s+(\w+)", query, re.IGNORECASE)
    used_tables = {t[0] or t[1] for t in tables if t[0] or t[1]}

    for table in used_tables:
        if table.lower() not in ALLOWED_TABLES:
            return False, f"Table '{table}' is not allowed. Allowed: {ALLOWED_TABLES}"

    return True, "OK"


def _db_path() -> Path:
    return Path(DB_PATH).expanduser().resolve()


def ensure_database() -> None:
    """Create the bundled sample database only if no database file exists."""
    db_path = _db_path()

    if db_path.is_file():
        return

    if db_path.exists():
        raise RuntimeError(f"Database path exists but is not a file: {db_path}")

    # Import lazily to avoid a circular import at module load time.
    from app.scripts.create_db import create_database

    create_database(str(db_path))


def _connect_readonly() -> sqlite3.Connection:
    ensure_database()
    db_path = _db_path()

    if not db_path.is_file():
        raise sqlite3.OperationalError(f"unable to open database file: {db_path}")

    # Read-only mode prevents accidental writes and avoids needing directory
    # write permission for ordinary SELECT queries.
    uri = db_path.as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=QUERY_TIMEOUT_SECONDS)
    conn.execute(f"PRAGMA busy_timeout = {QUERY_TIMEOUT_SECONDS * 1000}")
    conn.execute("PRAGMA query_only = ON")
    return conn


def _append_limit(query: str) -> str:
    if re.search(r"\bLIMIT\b", query, re.IGNORECASE):
        return query
    return query.rstrip("; \n\t") + f" LIMIT {MAX_ROWS}"


def run_sql(query: str) -> str:
    safe, msg = is_safe_query(query)
    if not safe:
        return f"Blocked: {msg}"

    conn: Optional[sqlite3.Connection] = None
    try:
        conn = _connect_readonly()
        query = _append_limit(query)

        cursor = conn.cursor()
        cursor.execute(query)
        rows = cursor.fetchmany(MAX_ROWS + 1)
        columns = [desc[0] for desc in cursor.description] if cursor.description else []

        if not rows:
            return "No rows returned."

        # Format nicely
        result = " | ".join(columns) + "\n"
        result += "-" * 40 + "\n"
        for row in rows[:MAX_ROWS]:
            result += " | ".join(str(v) for v in row) + "\n"

        if len(rows) > MAX_ROWS:
            result += f"\n(Results truncated to {MAX_ROWS} rows)"

        return result

    except Exception as e:
        return f"SQL Error: {str(e)}"

    finally:
        if conn is not None:
            conn.close()


def schema_description() -> str:
    """Return table/column schema for allowed tables for SQL generation."""
    conn: Optional[sqlite3.Connection] = None
    try:
        conn = _connect_readonly()
        allowed = {t.lower() for t in ALLOWED_TABLES}
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()

        lines: list[str] = []
        for (table_name,) in tables:
            if table_name.lower() not in allowed:
                continue

            quoted_table = '"' + table_name.replace('"', '""') + '"'
            columns = conn.execute(f"PRAGMA table_info({quoted_table})").fetchall()
            column_descriptions = []
            for col in columns:
                # PRAGMA table_info: cid, name, type, notnull, dflt_value, pk
                name = col[1]
                col_type = col[2] or "ANY"
                constraints = []
                if col[5]:
                    constraints.append("PK")
                if col[3]:
                    constraints.append("NOT NULL")
                suffix = f" {' '.join(constraints)}" if constraints else ""
                column_descriptions.append(f"{name} {col_type}{suffix}")

            lines.append(f"Table {table_name}({', '.join(column_descriptions)})")

        if not lines:
            return "No allowed tables found in the database."

        return "\n".join(lines)

    except Exception as e:
        return f"Schema unavailable: {str(e)}"

    finally:
        if conn is not None:
            conn.close()
