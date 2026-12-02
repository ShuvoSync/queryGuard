# scripts/create_db.py
import os
import sqlite3

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_DB_PATH = os.path.join(PROJECT_DIR, "data", "sample.db")


def create_database(db_path: str | None = None) -> None:
    """Create the bundled sample SQLite database without overwriting existing data."""
    db_path = os.path.abspath(os.path.expanduser(db_path or DEFAULT_DB_PATH))
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    conn = sqlite3.connect(db_path)
    try:
        c = conn.cursor()

        c.execute("""CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY,
            name TEXT,
            email TEXT,
            country TEXT
        )""")

        c.execute("""CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY,
            name TEXT,
            price REAL,
            category TEXT
        )""")

        c.execute("""CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY,
            customer_id INTEGER,
            product_id INTEGER,
            quantity INTEGER,
            order_date TEXT,
            status TEXT
        )""")

        c.execute("""CREATE TABLE IF NOT EXISTS support_tickets (
            id INTEGER PRIMARY KEY,
            customer_id INTEGER,
            subject TEXT,
            status TEXT,
            created_at TEXT
        )""")

        # Sample data
        c.executemany("INSERT OR IGNORE INTO customers VALUES (?, ?, ?, ?)", [
            (1, "Alice", "alice@email.com", "UAE"),
            (2, "Bob", "bob@email.com", "UAE"),
            (3, "Charlie", "charlie@email.com", "KSA"),
        ])

        c.executemany("INSERT OR IGNORE INTO products VALUES (?, ?, ?, ?)", [
            (1, "Laptop Pro", 4500, "Electronics"),
            (2, "Wireless Mouse", 120, "Accessories"),
            (3, "Monitor 27", 900, "Electronics"),
        ])

        c.executemany("INSERT OR IGNORE INTO orders VALUES (?, ?, ?, ?, ?, ?)", [
            (1, 1, 1, 1, "2025-11-01", "delivered"),
            (2, 2, 2, 2, "2025-11-15", "shipped"),
            (3, 1, 3, 1, "2025-11-20", "processing"),
        ])

        c.executemany("INSERT OR IGNORE INTO support_tickets VALUES (?, ?, ?, ?, ?)", [
            (1, 1, "Late delivery", "open", "2025-11-21"),
            (2, 2, "Wrong item", "closed", "2025-11-10"),
        ])

        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    create_database()
    print("Database created successfully")
