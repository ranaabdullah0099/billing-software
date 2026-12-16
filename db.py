# db.py
import sqlite3
from datetime import datetime

DB_NAME = "billing.db"


class Database:
    def __init__(self, db_name=DB_NAME):
        self.conn = sqlite3.connect(db_name)
        self.conn.row_factory = sqlite3.Row
        self.cursor = self.conn.cursor()
        self._migrate()
        self.create_tables()

    def _migrate(self):
        try:
            # customers
            self.cursor.execute("PRAGMA table_info(customers)")
            cols = [r[1] for r in self.cursor.fetchall()]
            if cols:
                additions = {
                    "contact_person": "TEXT",
                    "balance_type": "TEXT DEFAULT 'receivable'",
                    "status": "TEXT DEFAULT 'active'",
                }
                for col, typ in additions.items():
                    if col not in cols:
                        self.cursor.execute(f"ALTER TABLE customers ADD COLUMN {col} {typ}")

            # payments
            self.cursor.execute("PRAGMA table_info(payments)")
            pcols = [r[1] for r in self.cursor.fetchall()]
            if pcols and "payment_method" not in pcols:
                self.cursor.execute(
                    "ALTER TABLE payments ADD COLUMN payment_method TEXT DEFAULT 'Cash'")

            # products
            self.cursor.execute("PRAGMA table_info(products)")
            prcols = [r[1] for r in self.cursor.fetchall()]
            if prcols:
                if "status" not in prcols:
                    self.cursor.execute(
                        "ALTER TABLE products ADD COLUMN status TEXT DEFAULT 'active'")
                if "unit" not in prcols:
                    self.cursor.execute(
                        "ALTER TABLE products ADD COLUMN unit TEXT DEFAULT 'pcs'")

            # invoices
            self.cursor.execute("PRAGMA table_info(invoices)")
            icols = [r[1] for r in self.cursor.fetchall()]
            if icols:
                if "status" not in icols:
                    self.cursor.execute(
                        "ALTER TABLE invoices ADD COLUMN status TEXT DEFAULT 'draft'")
                if "discount" not in icols:
                    self.cursor.execute(
                        "ALTER TABLE invoices ADD COLUMN discount REAL DEFAULT 0")

            self.conn.commit()
        except sqlite3.Error as e:
            print(f"[DB Migration Warning] {e}")

    def create_tables(self):
        self.cursor.executescript("""
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_name TEXT NOT NULL,
                contact_person TEXT,
                phone TEXT,
                address TEXT,
                opening_balance REAL DEFAULT 0,
                balance_type TEXT DEFAULT 'receivable',
                status TEXT DEFAULT 'active',
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                rate REAL NOT NULL,
                unit TEXT DEFAULT 'pcs',
                status TEXT DEFAULT 'active'
            );

            CREATE TABLE IF NOT EXISTS invoices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_no TEXT UNIQUE,
                customer_id INTEGER,
                total_amount REAL,
                paid_amount REAL DEFAULT 0,
                discount REAL DEFAULT 0,
                date TEXT,
                notes TEXT,
                status TEXT DEFAULT 'draft',
                FOREIGN KEY(customer_id) REFERENCES customers(id)
            );

            CREATE TABLE IF NOT EXISTS invoice_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_id INTEGER,
                product_id INTEGER,
                product_name TEXT,
                rate REAL,
                quantity REAL,
                amount REAL,
                FOREIGN KEY(invoice_id) REFERENCES invoices(id)
            );

            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER,
                amount REAL,
                date TEXT,
                payment_method TEXT DEFAULT 'Cash',
                notes TEXT,
                FOREIGN KEY(customer_id) REFERENCES customers(id)
            );

            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT,
                description TEXT,
                amount REAL,
                date TEXT
            );
        """)
        self.conn.commit()

    def execute(self, query, params=()):
        cur = self.cursor.execute(query, params)
        self.conn.commit()
        return cur

    def fetchall(self, query, params=()):
        self.cursor.execute(query, params)
        return [dict(r) for r in self.cursor.fetchall()]

    def fetchone(self, query, params=()):
        self.cursor.execute(query, params)
        row = self.cursor.fetchone()
        return dict(row) if row else None

    def close(self):
        self.conn.close()


_db = None

def get_db():
    global _db
    if _db is None:
        _db = Database()
    return _db