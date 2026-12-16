# client.py
import csv
from datetime import datetime
from db import get_db


class BillingClient:
    def __init__(self):
        self.db = get_db()

    # ==================================================
    # CUSTOMERS
    # ==================================================
    def add_customer(self, company_name, contact_person="", phone="",
                     address="", opening_balance=0.0, balance_type="receivable"):
        if not company_name.strip():
            raise ValueError("Company name required")
        if balance_type not in ("payable", "receivable"):
            raise ValueError("balance_type must be 'payable' or 'receivable'")

        existing = self.db.fetchone(
            "SELECT id FROM customers WHERE LOWER(company_name) = LOWER(?)",
            (company_name.strip(),)
        )
        if existing:
            raise ValueError(
                f"'{company_name.strip()}' already exists! Same name allowed nahi hai."
            )

        cur = self.db.execute(
            """INSERT INTO customers
               (company_name, contact_person, phone, address,
                opening_balance, balance_type, status, created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (company_name.strip(), contact_person, phone, address,
             float(opening_balance), balance_type, "active",
             datetime.now().strftime("%Y-%m-%d"))
        )
        return cur.lastrowid

    def get_customers(self, include_inactive=False, search=""):
        q = "SELECT * FROM customers WHERE 1=1"
        params = []
        if not include_inactive:
            q += " AND status='active'"
        if search:
            q += " AND (company_name LIKE ? OR contact_person LIKE ? OR phone LIKE ?)"
            like = f"%{search}%"
            params += [like, like, like]
        q += " ORDER BY company_name"

        customers = self.db.fetchall(q, tuple(params))
        for c in customers:
            cid = c["id"]
            sales = self.db.fetchone(
                "SELECT COALESCE(SUM(total_amount - paid_amount),0) AS v "
                "FROM invoices WHERE customer_id=?", (cid,)
            )["v"]
            pays = self.db.fetchone(
                "SELECT COALESCE(SUM(amount),0) AS v FROM payments WHERE customer_id=?",
                (cid,)
            )["v"]

            opening = c["opening_balance"]
            if c["balance_type"] == "payable":
                opening = -abs(opening)
            else:
                opening = abs(opening)

            net = opening + sales - pays
            c["net_balance"] = net
            c["net_type"] = "receivable" if net >= 0 else "payable"
        return customers

    def get_customer(self, customer_id):
        return self.db.fetchone("SELECT * FROM customers WHERE id=?", (customer_id,))

    def update_customer(self, customer_id, **fields):
        allowed = {"company_name", "contact_person", "phone", "address",
                   "opening_balance", "balance_type"}

        if "company_name" in fields:
            new_name = (fields["company_name"] or "").strip()
            if not new_name:
                raise ValueError("Company name required")
            existing = self.db.fetchone(
                "SELECT id FROM customers WHERE LOWER(company_name) = LOWER(?) AND id != ?",
                (new_name, customer_id)
            )
            if existing:
                raise ValueError(
                    f"'{new_name}' already exists! Doosre customer ka same name allowed nahi."
                )
            fields["company_name"] = new_name

        sets, params = [], []
        for k, v in fields.items():
            if k in allowed:
                sets.append(f"{k}=?")
                params.append(v)
        if not sets:
            return
        params.append(customer_id)
        self.db.execute(f"UPDATE customers SET {', '.join(sets)} WHERE id=?", tuple(params))

    def set_customer_status(self, customer_id, status):
        if status not in ("active", "inactive"):
            raise ValueError("Invalid status")
        self.db.execute("UPDATE customers SET status=? WHERE id=?", (status, customer_id))

    def toggle_customer_status(self, customer_id):
        c = self.get_customer(customer_id)
        if not c:
            return None
        new = "inactive" if c["status"] == "active" else "active"
        self.set_customer_status(customer_id, new)
        return new

    def delete_customer(self, customer_id):
        inv = self.db.fetchone(
            "SELECT COUNT(*) AS c FROM invoices WHERE customer_id=?", (customer_id,))["c"]
        pay = self.db.fetchone(
            "SELECT COUNT(*) AS c FROM payments WHERE customer_id=?", (customer_id,))["c"]
        if inv or pay:
            raise ValueError(
                f"Cannot delete: {inv} invoice(s) and {pay} payment(s) exist.\n"
                "Mark as INACTIVE instead."
            )
        self.db.execute("DELETE FROM customers WHERE id=?", (customer_id,))

    def get_customer_balance(self, customer_id):
        """Return net balance of a single customer."""
        c = self.get_customer(customer_id)
        if not c:
            return 0
        sales = self.db.fetchone(
            "SELECT COALESCE(SUM(total_amount - paid_amount),0) AS v "
            "FROM invoices WHERE customer_id=?", (customer_id,))["v"]
        pays = self.db.fetchone(
            "SELECT COALESCE(SUM(amount),0) AS v FROM payments WHERE customer_id=?",
            (customer_id,))["v"]
        opening = c["opening_balance"]
        opening = -abs(opening) if c["balance_type"] == "payable" else abs(opening)
        return opening + sales - pays

    # ---------- IMPORT / EXPORT ----------
    def export_customers_csv(self, filepath, include_inactive=True):
        customers = self.get_customers(include_inactive=include_inactive)
        headers = ["company_name", "contact_person", "phone", "address",
                   "opening_balance", "balance_type", "status"]
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=headers)
            w.writeheader()
            for c in customers:
                w.writerow({k: c.get(k, "") for k in headers})
        return len(customers)

    def import_customers_csv(self, filepath):
        added = skipped = 0
        errors = []
        with open(filepath, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for i, row in enumerate(reader, start=2):
                try:
                    company = (row.get("company_name") or "").strip()
                    if not company:
                        skipped += 1
                        continue
                    bal_type = (row.get("balance_type") or "receivable").strip().lower()
                    if bal_type not in ("payable", "receivable"):
                        bal_type = "receivable"
                    new_id = self.add_customer(
                        company_name=company,
                        contact_person=row.get("contact_person", ""),
                        phone=row.get("phone", ""),
                        address=row.get("address", ""),
                        opening_balance=float(row.get("opening_balance") or 0),
                        balance_type=bal_type,
                    )
                    status = (row.get("status") or "active").strip().lower()
                    if status == "inactive":
                        self.set_customer_status(new_id, "inactive")
                    added += 1
                except ValueError as e:
                    skipped += 1
                    errors.append(f"Row {i}: {e}")
                except Exception as e:
                    errors.append(f"Row {i}: {e}")
        return added, skipped, errors

    # ==================================================
    # PRODUCTS
    # ==================================================
    def add_product(self, name, rate, unit="pcs"):
        if not name.strip():
            raise ValueError("Product name required")
        if float(rate) <= 0:
            raise ValueError("Rate must be > 0")

        existing = self.db.fetchone(
            "SELECT id FROM products WHERE LOWER(name) = LOWER(?)",
            (name.strip(),)
        )
        if existing:
            raise ValueError(f"'{name.strip()}' already exists!")

        cur = self.db.execute(
            "INSERT INTO products (name, rate, unit, status) VALUES (?,?,?,?)",
            (name.strip(), float(rate), unit or "pcs", "active"))
        return cur.lastrowid

    def get_products(self, include_inactive=False, search=""):
        q = "SELECT * FROM products WHERE 1=1"
        params = []
        if not include_inactive:
            q += " AND status='active'"
        if search:
            q += " AND name LIKE ?"
            params.append(f"%{search}%")
        q += " ORDER BY name"
        return self.db.fetchall(q, tuple(params))

    def get_product(self, product_id):
        return self.db.fetchone("SELECT * FROM products WHERE id=?", (product_id,))

    def update_product(self, product_id, **fields):
        allowed = {"name", "rate", "unit"}

        if "name" in fields:
            new_name = (fields["name"] or "").strip()
            if not new_name:
                raise ValueError("Product name required")
            existing = self.db.fetchone(
                "SELECT id FROM products WHERE LOWER(name) = LOWER(?) AND id != ?",
                (new_name, product_id)
            )
            if existing:
                raise ValueError(f"'{new_name}' already exists!")
            fields["name"] = new_name

        if "rate" in fields:
            try:
                fields["rate"] = float(fields["rate"])
            except (ValueError, TypeError):
                raise ValueError("Invalid rate")
            if fields["rate"] <= 0:
                raise ValueError("Rate must be > 0")

        sets, params = [], []
        for k, v in fields.items():
            if k in allowed:
                sets.append(f"{k}=?")
                params.append(v)
        if not sets:
            return
        params.append(product_id)
        self.db.execute(f"UPDATE products SET {', '.join(sets)} WHERE id=?", tuple(params))

    def set_product_status(self, product_id, status):
        if status not in ("active", "inactive"):
            raise ValueError("Invalid status")
        self.db.execute("UPDATE products SET status=? WHERE id=?", (status, product_id))

    def toggle_product_status(self, product_id):
        p = self.get_product(product_id)
        if not p:
            return None
        new = "inactive" if p["status"] == "active" else "active"
        self.set_product_status(product_id, new)
        return new

    def delete_product(self, product_id):
        used = self.db.fetchone(
            "SELECT COUNT(*) AS c FROM invoice_items WHERE product_id=?", (product_id,))["c"]
        if used:
            raise ValueError(
                f"Cannot delete: product used in {used} invoice(s).\n"
                "Mark as INACTIVE instead."
            )
        self.db.execute("DELETE FROM products WHERE id=?", (product_id,))

    # ==================================================
    # INVOICES
    # ==================================================
    def generate_invoice_no(self):
        return f"INV-{datetime.now().strftime('%Y%m%d%H%M%S')}"

    def create_invoice(self, customer_id, items, paid_amount=0.0, notes="",
                       discount=0.0, invoice_no=None, date=None):
        """Create a draft invoice."""
        if not items:
            raise ValueError("Invoice must have at least one item")
        if not customer_id:
            raise ValueError("Customer required")

        subtotal = sum(i["rate"] * i["quantity"] for i in items)
        discount = float(discount or 0)
        if discount < 0:
            discount = 0
        if discount > subtotal:
            discount = subtotal
        total = subtotal - discount

        inv_no = (invoice_no or self.generate_invoice_no()).strip()
        date = date or datetime.now().strftime("%Y-%m-%d")

        cur = self.db.execute(
            "INSERT INTO invoices (invoice_no, customer_id, total_amount, "
            "paid_amount, discount, date, notes, status) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (inv_no, customer_id, total, float(paid_amount),
             discount, date, notes, "draft"))
        inv_id = cur.lastrowid

        for it in items:
            amount = it["rate"] * it["quantity"]
            self.db.execute(
                "INSERT INTO invoice_items (invoice_id, product_id, "
                "product_name, rate, quantity, amount) VALUES (?,?,?,?,?,?)",
                (inv_id, it.get("product_id"), it["product_name"],
                 it["rate"], it["quantity"], amount))
        return inv_id, inv_no, total

    def update_invoice(self, invoice_id, customer_id=None, items=None,
                       discount=None, invoice_no=None, date=None, notes=None):
        """Update existing invoice + replace its items."""
        inv = self.get_invoice(invoice_id)
        if not inv:
            raise ValueError("Invoice not found")

        # Compute new total if items provided
        if items is not None:
            subtotal = sum(i["rate"] * i["quantity"] for i in items)
            disc = float(discount if discount is not None else 0)
            if disc < 0:
                disc = 0
            if disc > subtotal:
                disc = subtotal
            total = subtotal - disc
        else:
            total = inv["total_amount"]
            disc = discount if discount is not None else inv.get("discount", 0)

        # Update main row
        self.db.execute(
            "UPDATE invoices SET customer_id=?, total_amount=?, discount=?, "
            "invoice_no=?, date=?, notes=? WHERE id=?",
            (customer_id or inv["customer_id"], total, disc,
             invoice_no or inv["invoice_no"],
             date or inv["date"],
             notes if notes is not None else inv.get("notes"),
             invoice_id))

        # Replace items
        if items is not None:
            self.db.execute("DELETE FROM invoice_items WHERE invoice_id=?",
                            (invoice_id,))
            for it in items:
                amount = it["rate"] * it["quantity"]
                self.db.execute(
                    "INSERT INTO invoice_items (invoice_id, product_id, "
                    "product_name, rate, quantity, amount) VALUES (?,?,?,?,?,?)",
                    (invoice_id, it.get("product_id"), it["product_name"],
                     it["rate"], it["quantity"], amount))
        return invoice_id, total

    def get_invoices(self):
        return self.db.fetchall("""
            SELECT i.*, c.company_name AS customer_name
            FROM invoices i LEFT JOIN customers c ON i.customer_id = c.id
            ORDER BY i.id DESC
        """)

    def get_invoice(self, invoice_id):
        return self.db.fetchone("SELECT * FROM invoices WHERE id=?", (invoice_id,))

    def get_invoice_items(self, invoice_id):
        return self.db.fetchall(
            "SELECT * FROM invoice_items WHERE invoice_id=?", (invoice_id,))

    def delete_invoice(self, invoice_id):
        self.db.execute("DELETE FROM invoice_items WHERE invoice_id=?", (invoice_id,))
        self.db.execute("DELETE FROM invoices WHERE id=?", (invoice_id,))
    def finalize_invoice(self, invoice_id):
        """Mark invoice as final (locked)."""
        inv = self.get_invoice(invoice_id)
        if not inv:
            raise ValueError("Invoice not found")
        if inv.get("status") == "final":
            raise ValueError("Invoice already finalized")
        self.db.execute(
            "UPDATE invoices SET status='final' WHERE id=?", (invoice_id,))
        return True

    def get_invoice_status(self, invoice_id):
        inv = self.get_invoice(invoice_id)
        return inv.get("status", "draft") if inv else None

    # ==================================================
    # PAYMENTS
    # ==================================================
    def add_payment(self, customer_id, amount, date=None,
                    payment_method="Cash", notes=""):
        if float(amount) <= 0:
            raise ValueError("Amount must be > 0")
        if not customer_id:
            raise ValueError("Customer required")
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")
        cur = self.db.execute(
            "INSERT INTO payments (customer_id, amount, date, payment_method, notes) "
            "VALUES (?,?,?,?,?)",
            (customer_id, float(amount), date, payment_method or "Cash", notes))
        return cur.lastrowid

    def get_payment(self, payment_id):
        """Get a single payment by ID."""
        return self.db.fetchone("SELECT * FROM payments WHERE id=?", (payment_id,))

    def update_payment(self, payment_id, customer_id=None, amount=None,
                       date=None, payment_method=None, notes=None):
        """Update an existing payment."""
        fields = {}
        if customer_id is not None:
            fields["customer_id"] = customer_id
        if amount is not None:
            if float(amount) <= 0:
                raise ValueError("Amount must be > 0")
            fields["amount"] = float(amount)
        if date is not None:
            fields["date"] = date
        if payment_method is not None:
            fields["payment_method"] = payment_method or "Cash"
        if notes is not None:
            fields["notes"] = notes

        if not fields:
            return
        sets = ", ".join(f"{k}=?" for k in fields)
        params = list(fields.values()) + [payment_id]
        self.db.execute(f"UPDATE payments SET {sets} WHERE id=?", tuple(params))

    def get_payments(self):
        return self.db.fetchall("""
            SELECT p.*, c.company_name AS customer_name
            FROM payments p LEFT JOIN customers c ON p.customer_id = c.id
            ORDER BY p.date DESC, p.id DESC
        """)

    def get_payments_for_customer(self, customer_id):
        return self.db.fetchall(
            "SELECT * FROM payments WHERE customer_id=? ORDER BY date DESC, id DESC",
            (customer_id,))

    def delete_payment(self, payment_id):
        self.db.execute("DELETE FROM payments WHERE id=?", (payment_id,))

    # ==================================================
    # EXPENSES
    # ==================================================
    def add_expense(self, category, description, amount):
        if float(amount) <= 0:
            raise ValueError("Amount must be > 0")
        cur = self.db.execute(
            "INSERT INTO expenses (category, description, amount, date) VALUES (?,?,?,?)",
            (category, description, float(amount),
             datetime.now().strftime("%Y-%m-%d")))
        return cur.lastrowid

    def get_expenses(self):
        return self.db.fetchall("SELECT * FROM expenses ORDER BY id DESC")

    # ==================================================
    # COMPANY SETTINGS
    # ==================================================
    def get_company(self):
        """Return company info dict or None if not set."""
        return self.db.fetchone("SELECT * FROM company WHERE id=1")

    def save_company(self, company_name, phone="", email="",
                     address="", website="", logo_bytes=None):
        """Insert or update company row (id=1)."""
        if not company_name.strip():
            raise ValueError("Company name required")

        existing = self.db.fetchone("SELECT * FROM company WHERE id=1")
        if existing:
            # Update — logo only if provided (else keep old)
            if logo_bytes is not None:
                self.db.execute(
                    "UPDATE company SET company_name=?, phone=?, email=?, "
                    "address=?, website=?, logo=? WHERE id=1",
                    (company_name.strip(), phone, email, address, website, logo_bytes))
            else:
                self.db.execute(
                    "UPDATE company SET company_name=?, phone=?, email=?, "
                    "address=?, website=? WHERE id=1",
                    (company_name.strip(), phone, email, address, website))
        else:
            self.db.execute(
                "INSERT INTO company (id, company_name, phone, email, "
                "address, website, logo) VALUES (1, ?,?,?,?,?,?)",
                (company_name.strip(), phone, email, address, website, logo_bytes))
        return True

    def has_company(self):
        c = self.get_company()
        return bool(c and c.get("company_name"))
    
    # ==================================================
    # REPORTS
    # ==================================================
    def get_dashboard_summary(self):
        total_sales = self.db.fetchone(
            "SELECT COALESCE(SUM(total_amount),0) AS v FROM invoices")["v"]
        total_received_inv = self.db.fetchone(
            "SELECT COALESCE(SUM(paid_amount),0) AS v FROM invoices")["v"]
        extra_payments = self.db.fetchone(
            "SELECT COALESCE(SUM(amount),0) AS v FROM payments")["v"]
        total_expenses = self.db.fetchone(
            "SELECT COALESCE(SUM(amount),0) AS v FROM expenses")["v"]
        total_received = total_received_inv + extra_payments
        receivable = total_sales - total_received
        profit = total_received - total_expenses
        return {
            "total_sales": total_sales,
            "total_received": total_received,
            "receivable": receivable,
            "total_expenses": total_expenses,
            "net_profit": profit,
        }

    def get_customer_report(self):
        return self.get_customers(include_inactive=True)

    def get_expense_report(self):
        return self.db.fetchall("""
            SELECT category, SUM(amount) AS total, COUNT(*) AS count
            FROM expenses GROUP BY category ORDER BY total DESC
        """)
        
    def finalize_invoice(self, invoice_id):
        inv = self.get_invoice(invoice_id)
        if not inv:
            raise ValueError("Invoice not found")
        if inv.get("status") == "final":
            raise ValueError("Invoice already finalized")
        self.db.execute(
            "UPDATE invoices SET status='final' WHERE id=?", (invoice_id,))
        return True

    def get_invoice_status(self, invoice_id):
        inv = self.get_invoice(invoice_id)
        return inv.get("status", "draft") if inv else None
    
    def set_invoice_status(self, invoice_id, status):
        """Set invoice status: draft or final."""
        if status not in ("draft", "final"):
            raise ValueError("Status must be 'draft' or 'final'")
        inv = self.get_invoice(invoice_id)
        if not inv:
            raise ValueError("Invoice not found")
        self.db.execute(
            "UPDATE invoices SET status=? WHERE id=?", (status, invoice_id))
        return True
    
    # ==================================================
    # EXPENSES
    # ==================================================
    def add_expense(self, category, description, amount, date=None):
        if float(amount) <= 0:
            raise ValueError("Amount must be > 0")
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")
        cur = self.db.execute(
            "INSERT INTO expenses (category, description, amount, date) "
            "VALUES (?,?,?,?)",
            (category or "Other", description or "", float(amount), date))
        return cur.lastrowid

    def get_expense(self, expense_id):
        return self.db.fetchone("SELECT * FROM expenses WHERE id=?", (expense_id,))

    def get_expenses(self, search=""):
        q = "SELECT * FROM expenses WHERE 1=1"
        params = []
        if search:
            q += " AND (category LIKE ? OR description LIKE ?)"
            like = f"%{search}%"
            params += [like, like]
        q += " ORDER BY date DESC, id DESC"
        return self.db.fetchall(q, tuple(params))

    def update_expense(self, expense_id, category=None, description=None,
                       amount=None, date=None):
        fields = {}
        if category is not None:
            fields["category"] = category or "Other"
        if description is not None:
            fields["description"] = description
        if amount is not None:
            if float(amount) <= 0:
                raise ValueError("Amount must be > 0")
            fields["amount"] = float(amount)
        if date is not None:
            fields["date"] = date

        if not fields:
            return
        sets = ", ".join(f"{k}=?" for k in fields)
        params = list(fields.values()) + [expense_id]
        self.db.execute(f"UPDATE expenses SET {sets} WHERE id=?", tuple(params))

    def delete_expense(self, expense_id):
        self.db.execute("DELETE FROM expenses WHERE id=?", (expense_id,))

    def get_total_expenses(self):
        return self.db.fetchone(
            "SELECT COALESCE(SUM(amount),0) AS v FROM expenses")["v"]
        
    # ==================================================
    # REPORTS (Date Range)
    # ==================================================
    def _date_where(self, col, date_from=None, date_to=None):
        """Return (sql_fragment, params) for date range filter.
        Dates stored as 'YYYY-MM-DD' or 'DD-MM-YYYY' — handle both.
        """
        return "", []

    def _normalize_date_for_sql(self, date_str):
        """Convert DD-MM-YYYY to YYYY-MM-DD for reliable comparison."""
        if not date_str:
            return ""
        s = date_str.strip()
        for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y"):
            try:
                return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue
        return s

    def get_reports_summary(self, date_from=None, date_to=None):
        """P&L summary filtered by date range."""
        df = self._normalize_date_for_sql(date_from)
        dt = self._normalize_date_for_sql(date_to)

        # Invoices — date filter
        inv_q = "SELECT COALESCE(SUM(total_amount),0) AS total, " \
                "COALESCE(SUM(paid_amount),0) AS paid, COUNT(*) AS cnt FROM invoices WHERE 1=1"
        inv_p = []
        if df:
            inv_q += " AND date >= ?"
            inv_p.append(df)
        if dt:
            inv_q += " AND date <= ?"
            inv_p.append(dt)
        inv_row = self.db.fetchone(inv_q, tuple(inv_p))
        total_sales = inv_row["total"]
        invoice_paid = inv_row["paid"]
        invoice_count = inv_row["cnt"]

        # Payments — date filter
        pay_q = "SELECT COALESCE(SUM(amount),0) AS total, COUNT(*) AS cnt FROM payments WHERE 1=1"
        pay_p = []
        if df:
            pay_q += " AND date >= ?"
            pay_p.append(df)
        if dt:
            pay_q += " AND date <= ?"
            pay_p.append(dt)
        pay_row = self.db.fetchone(pay_q, tuple(pay_p))
        payments_total = pay_row["total"]
        payments_count = pay_row["cnt"]

        # Expenses — date filter
        exp_q = "SELECT COALESCE(SUM(amount),0) AS total, COUNT(*) AS cnt FROM expenses WHERE 1=1"
        exp_p = []
        if df:
            exp_q += " AND date >= ?"
            exp_p.append(df)
        if dt:
            exp_q += " AND date <= ?"
            exp_p.append(dt)
        exp_row = self.db.fetchone(exp_q, tuple(exp_p))
        total_expenses = exp_row["total"]
        expenses_count = exp_row["cnt"]

        total_received = invoice_paid + payments_total
        receivable = total_sales - total_received
        net_profit = total_received - total_expenses

        return {
            "total_sales": total_sales,
            "invoice_paid": invoice_paid,
            "payments_total": payments_total,
            "total_received": total_received,
            "receivable": receivable,
            "total_expenses": total_expenses,
            "net_profit": net_profit,
            "invoice_count": invoice_count,
            "payments_count": payments_count,
            "expenses_count": expenses_count,
        }

    def get_customer_ledger(self, date_from=None, date_to=None):
        """Per customer: opening, sales in range, paid in range, balance."""
        df = self._normalize_date_for_sql(date_from)
        dt = self._normalize_date_for_sql(date_to)

        customers = self.db.fetchall("SELECT * FROM customers ORDER BY company_name")
        result = []
        for c in customers:
            cid = c["id"]

            # Sales in range (all invoices, draft+final)
            sq = "SELECT COALESCE(SUM(total_amount),0) AS s, COALESCE(SUM(paid_amount),0) AS p " \
                 "FROM invoices WHERE customer_id=?"
            sp = [cid]
            if df:
                sq += " AND date >= ?"
                sp.append(df)
            if dt:
                sq += " AND date <= ?"
                sp.append(dt)
            srow = self.db.fetchone(sq, tuple(sp))
            sales = srow["s"]
            inv_paid = srow["p"]

            # Payments in range
            pq = "SELECT COALESCE(SUM(amount),0) AS p FROM payments WHERE customer_id=?"
            pp = [cid]
            if df:
                pq += " AND date >= ?"
                pp.append(df)
            if dt:
                pq += " AND date <= ?"
                pp.append(dt)
            pays = self.db.fetchone(pq, tuple(pp))["p"]

            opening = c["opening_balance"]
            if c["balance_type"] == "payable":
                opening = -abs(opening)
            else:
                opening = abs(opening)

            total_paid = inv_paid + pays
            balance = opening + sales - total_paid

            result.append({
                "id": cid,
                "company_name": c["company_name"],
                "contact_person": c["contact_person"] or "",
                "phone": c["phone"] or "",
                "status": c["status"],
                "opening": opening,
                "sales": sales,
                "paid": total_paid,
                "balance": balance,
            })
        return result

    def get_invoice_report(self, date_from=None, date_to=None):
        df = self._normalize_date_for_sql(date_from)
        dt = self._normalize_date_for_sql(date_to)

        q = """
            SELECT i.id, i.invoice_no, i.date, i.total_amount, i.paid_amount,
                   i.discount, i.status, c.company_name AS customer_name
            FROM invoices i LEFT JOIN customers c ON i.customer_id = c.id
            WHERE 1=1
        """
        p = []
        if df:
            q += " AND i.date >= ?"
            p.append(df)
        if dt:
            q += " AND i.date <= ?"
            p.append(dt)
        q += " ORDER BY i.date DESC, i.id DESC"
        return self.db.fetchall(q, tuple(p))

    def get_payment_report(self, date_from=None, date_to=None):
        df = self._normalize_date_for_sql(date_from)
        dt = self._normalize_date_for_sql(date_to)

        q = """
            SELECT p.id, p.date, p.amount, p.payment_method, p.notes,
                   c.company_name AS customer_name
            FROM payments p LEFT JOIN customers c ON p.customer_id = c.id
            WHERE 1=1
        """
        p = []
        if df:
            q += " AND p.date >= ?"
            p.append(df)
        if dt:
            q += " AND p.date <= ?"
            p.append(dt)
        q += " ORDER BY p.date DESC, p.id DESC"
        rows = self.db.fetchall(q, tuple(p))

        # Method-wise breakdown
        breakdown = {}
        for r in rows:
            m = r.get("payment_method") or "Cash"
            breakdown[m] = breakdown.get(m, 0) + (r["amount"] or 0)
        return rows, breakdown

    def get_expense_report_range(self, date_from=None, date_to=None):
        """Category-wise breakdown + full list."""
        df = self._normalize_date_for_sql(date_from)
        dt = self._normalize_date_for_sql(date_to)

        # List
        q = "SELECT * FROM expenses WHERE 1=1"
        p = []
        if df:
            q += " AND date >= ?"
            p.append(df)
        if dt:
            q += " AND date <= ?"
            p.append(dt)
        q += " ORDER BY date DESC, id DESC"
        rows = self.db.fetchall(q, tuple(p))

        # Category breakdown
        q2 = "SELECT category, SUM(amount) AS total, COUNT(*) AS count FROM expenses WHERE 1=1"
        p2 = []
        if df:
            q2 += " AND date >= ?"
            p2.append(df)
        if dt:
            q2 += " AND date <= ?"
            p2.append(dt)
        q2 += " GROUP BY category ORDER BY total DESC"
        breakdown = self.db.fetchall(q2, tuple(p2))

        return rows, breakdown
    

    # ==================================================
    # COMPANY LEDGER / TRANSACTIONS
    # ==================================================
    def get_company_transactions(self, customer_id, date_from=None, date_to=None):
        """
        Return unified list of transactions (invoices + payments) sorted by date.
        Each item: {type, date, ref_no, description, debit, credit, amount}
        - Invoice  -> debit (customer owes more)
        - Payment  -> credit (customer paid)
        Also computes running balance starting from opening.
        """
        customer = self.get_customer(customer_id)
        if not customer:
            return None, []

        df = self._normalize_date_for_sql(date_from)
        dt = self._normalize_date_for_sql(date_to)

        transactions = []

        # ---- Invoices ----
        inv_q = """
            SELECT id, invoice_no, date, total_amount, paid_amount, status, discount
            FROM invoices WHERE customer_id=?
        """
        inv_p = [customer_id]
        if df:
            inv_q += " AND date >= ?"
            inv_p.append(df)
        if dt:
            inv_q += " AND date <= ?"
            inv_p.append(dt)
        inv_q += " ORDER BY date, id"

        invoices = self.db.fetchall(inv_q, tuple(inv_p))
        for inv in invoices:
            transactions.append({
                "type": "invoice",
                "date": inv["date"],
                "ref_no": inv["invoice_no"],
                "description": f"Invoice {inv['invoice_no']}"
                               + (f" (Discount {inv['discount']:.2f})" if inv.get("discount") else ""),
                "debit": inv["total_amount"] or 0,    # amount invoiced -> debit
                "credit": 0,
                "status": inv.get("status", "draft"),
                "id": inv["id"],
            })

        # ---- Payments ----
        pay_q = """
            SELECT id, date, amount, payment_method, notes
            FROM payments WHERE customer_id=?
        """
        pay_p = [customer_id]
        if df:
            pay_q += " AND date >= ?"
            pay_p.append(df)
        if dt:
            pay_q += " AND date <= ?"
            pay_p.append(dt)
        pay_q += " ORDER BY date, id"

        payments = self.db.fetchall(pay_q, tuple(pay_p))
        for p in payments:
            transactions.append({
                "type": "payment",
                "date": p["date"],
                "ref_no": f"PAY-{p['id']}",
                "description": f"Payment ({p.get('payment_method') or 'Cash'})"
                               + (f" — {p['notes']}" if p.get("notes") else ""),
                "debit": 0,
                "credit": p["amount"] or 0,
                "status": "",
                "id": p["id"],
            })

        # Sort by date, then invoices before payments (same day)
        transactions.sort(key=lambda t: (t["date"] or "", 0 if t["type"] == "invoice" else 1))

        return customer, transactions

    def get_company_ledger_summary(self, customer_id, date_from=None, date_to=None):
        """Summary for company ledger: opening, invoiced, paid, net balance."""
        customer = self.get_customer(customer_id)
        if not customer:
            return None

        df = self._normalize_date_for_sql(date_from)
        dt = self._normalize_date_for_sql(date_to)

        # Opening balance (always from customer record)
        opening = customer["opening_balance"] or 0
        if customer["balance_type"] == "payable":
            opening = -abs(opening)
        else:
            opening = abs(opening)

        # Invoices in range
        inv_q = "SELECT COALESCE(SUM(total_amount),0) AS s, COALESCE(SUM(paid_amount),0) AS p FROM invoices WHERE customer_id=?"
        inv_p = [customer_id]
        if df:
            inv_q += " AND date >= ?"
            inv_p.append(df)
        if dt:
            inv_q += " AND date <= ?"
            inv_p.append(dt)
        inv_row = self.db.fetchone(inv_q, tuple(inv_p))
        invoiced = inv_row["s"]
        inv_paid = inv_row["p"]

        # Payments in range
        pay_q = "SELECT COALESCE(SUM(amount),0) AS p FROM payments WHERE customer_id=?"
        pay_p = [customer_id]
        if df:
            pay_q += " AND date >= ?"
            pay_p.append(df)
        if dt:
            pay_q += " AND date <= ?"
            pay_p.append(dt)
        extra_payments = self.db.fetchone(pay_q, tuple(pay_p))["p"]

        total_paid = inv_paid + extra_payments
        net = opening + invoiced - total_paid

        return {
            "customer": customer,
            "opening": opening,
            "invoiced": invoiced,
            "invoice_paid": inv_paid,
            "extra_payments": extra_payments,
            "total_paid": total_paid,
            "net_balance": net,
        }