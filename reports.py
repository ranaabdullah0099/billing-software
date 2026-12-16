# reports.py
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime, timedelta
import csv

PRIMARY = "#2c3e50"
ACCENT  = "#3498db"
SUCCESS = "#27ae60"
DANGER  = "#e74c3c"
WARN    = "#e67e22"
BG      = "#f5f6fa"


class ReportsTab:
    """Reports & Analytics tab."""

    def __init__(self, parent, api, on_change=None):
        self.parent = parent
        self.api = api
        self.on_change = on_change or (lambda: None)
        self.frame = parent

        self.current_report = "pl"   # pl | customer | invoice | payment | expense
        self._build()
        self.refresh()

    # ==================================================
    # UI BUILD
    # ==================================================
    def _build(self):
        f = self.frame

        # ---------- DATE RANGE BAR ----------
        dr = tk.LabelFrame(f, text="  Date Range  ",
                           font=("Segoe UI", 10, "bold"),
                           padx=10, pady=8, bg=BG, fg=PRIMARY)
        dr.pack(fill=tk.X, padx=10, pady=(6, 3))

        tk.Label(dr, text="From:", bg=BG,
                 font=("Segoe UI", 9)).grid(row=0, column=0, sticky="w")
        self.from_entry = tk.Entry(dr, width=14, font=("Segoe UI", 9),
                                   relief=tk.SOLID, bd=1)
        self.from_entry.grid(row=0, column=1, padx=(3, 15), ipady=2)

        tk.Label(dr, text="To:", bg=BG,
                 font=("Segoe UI", 9)).grid(row=0, column=2, sticky="w")
        self.to_entry = tk.Entry(dr, width=14, font=("Segoe UI", 9),
                                 relief=tk.SOLID, bd=1)
        self.to_entry.grid(row=0, column=3, padx=(3, 15), ipady=2)

        # Quick range buttons
        quick_frame = tk.Frame(dr, bg=BG)
        quick_frame.grid(row=0, column=4, padx=5)

        quick_btns = [
            ("Today", self._range_today),
            ("This Week", self._range_week),
            ("This Month", self._range_month),
            ("This Year", self._range_year),
            ("All Time", self._range_all),
        ]
        for text, cmd in quick_btns:
            tk.Button(quick_frame, text=text, bg="#ecf0f1", fg=PRIMARY,
                      font=("Segoe UI", 8, "bold"), relief=tk.FLAT,
                      padx=8, pady=3, cursor="hand2", command=cmd).pack(side=tk.LEFT, padx=2)

        tk.Button(dr, text="🔄  Apply", bg=ACCENT, fg="white",
                  font=("Segoe UI", 9, "bold"), relief=tk.FLAT,
                  padx=14, pady=4, cursor="hand2",
                  command=self._apply_filter).grid(row=0, column=5, padx=10)

        # ---------- REPORT TABS ----------
        rep_bar = tk.Frame(f, bg=BG)
        rep_bar.pack(fill=tk.X, padx=10, pady=(6, 3))

        self.rep_buttons = {}
        rep_defs = [
            ("pl", "📈  Profit & Loss"),
            ("customer", "👥  Customer Ledger"),
            ("invoice", "🧾  Invoices"),
            ("payment", "💰  Payments"),
            ("expense", "💸  Expenses"),
        ]
        for key, label in rep_defs:
            b = tk.Button(rep_bar, text=label, bg="#ecf0f1", fg=PRIMARY,
                          font=("Segoe UI", 9, "bold"), relief=tk.FLAT,
                          padx=14, pady=6, cursor="hand2",
                          command=lambda k=key: self._switch_report(k))
            b.pack(side=tk.LEFT, padx=3)
            self.rep_buttons[key] = b

        # ---------- ACTION BAR (Export) ----------
        action_bar = tk.Frame(f, bg=BG)
        action_bar.pack(fill=tk.X, padx=10, pady=(3, 3))

        tk.Button(action_bar, text="📊  Export CSV", bg="#8e44ad", fg="white",
                  font=("Segoe UI", 9, "bold"), relief=tk.FLAT,
                  padx=14, pady=4, cursor="hand2",
                  command=self._export_csv).pack(side=tk.RIGHT, padx=3)

        tk.Label(action_bar, text="", bg=BG, font=("Segoe UI", 9, "italic"),
                 fg="#7f8c8d").pack(side=tk.RIGHT, padx=10)

        # ---------- CONTENT AREA ----------
        # Canvas + scrollable frame (agar lambi list ho to scroll ho)
        content_frame = tk.Frame(f, bg="white", relief=tk.SOLID, bd=1)
        content_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(3, 8))

        self.canvas = tk.Canvas(content_frame, bg="white", highlightthickness=0)
        vsb = ttk.Scrollbar(content_frame, orient="vertical",
                            command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.content = tk.Frame(self.canvas, bg="white")
        self.canvas.create_window((0, 0), window=self.content, anchor="nw")

        self.content.bind("<Configure>",
                          lambda e: self.canvas.configure(
                              scrollregion=self.canvas.bbox("all")))

        # Default: All Time
        self._range_all()
        self._highlight_report_button("pl")

    # ==================================================
    # QUICK DATE RANGES
    # ==================================================
    def _set_dates(self, dfrom, dto):
        self.from_entry.delete(0, tk.END)
        self.from_entry.insert(0, dfrom.strftime("%d-%m-%Y"))
        self.to_entry.delete(0, tk.END)
        self.to_entry.insert(0, dto.strftime("%d-%m-%Y"))

    def _range_today(self):
        t = datetime.now()
        self._set_dates(t, t)
        self._apply_filter()

    def _range_week(self):
        t = datetime.now()
        start = t - timedelta(days=t.weekday())
        self._set_dates(start, t)
        self._apply_filter()

    def _range_month(self):
        t = datetime.now()
        start = t.replace(day=1)
        self._set_dates(start, t)
        self._apply_filter()

    def _range_year(self):
        t = datetime.now()
        start = t.replace(month=1, day=1)
        self._set_dates(start, t)
        self._apply_filter()

    def _range_all(self):
        self.from_entry.delete(0, tk.END)
        self.to_entry.delete(0, tk.END)
        self._apply_filter()

    # ==================================================
    # REPORT SWITCHING
    # ==================================================
    def _highlight_report_button(self, key):
        for k, b in self.rep_buttons.items():
            if k == key:
                b.config(bg=ACCENT, fg="white")
            else:
                b.config(bg="#ecf0f1", fg=PRIMARY)

    def _switch_report(self, key):
        self.current_report = key
        self._highlight_report_button(key)
        self._apply_filter()

    def _apply_filter(self):
        df = self.from_entry.get().strip()
        dt = self.to_entry.get().strip()
        self.refresh(date_from=df, date_to=dt)

    # ==================================================
    # REFRESH (dispatch)
    # ==================================================
    def refresh(self, date_from=None, date_to=None):
        # Clear content
        for w in self.content.winfo_children():
            w.destroy()
        if date_from is None:
            date_from = self.from_entry.get().strip()
        if date_to is None:
            date_to = self.to_entry.get().strip()

        if self.current_report == "pl":
            self._render_pl(date_from, date_to)
        elif self.current_report == "customer":
            self._render_customer_ledger(date_from, date_to)
        elif self.current_report == "invoice":
            self._render_invoices(date_from, date_to)
        elif self.current_report == "payment":
            self._render_payments(date_from, date_to)
        elif self.current_report == "expense":
            self._render_expenses(date_from, date_to)

    # ==================================================
    # 1) P&L SUMMARY
    # ==================================================
    def _render_pl(self, df, dt):
        s = self.api.get_reports_summary(date_from=df, date_to=dt)

        # Header
        tk.Label(self.content, text="📈  Profit & Loss Statement",
                 font=("Segoe UI", 16, "bold"), bg="white",
                 fg=PRIMARY).pack(pady=(15, 3), anchor="w", padx=20)
        period = f"{df or 'Start'}  →  {dt or 'Today'}"
        tk.Label(self.content, text=f"Period: {period}",
                 font=("Segoe UI", 10, "italic"), bg="white",
                 fg="#7f8c8d").pack(anchor="w", padx=20, pady=(0, 15))

        # Cards row
        cards_row = tk.Frame(self.content, bg="white")
        cards_row.pack(fill=tk.X, padx=20, pady=10)

        cards = [
            ("Total Sales", f"Rs. {s['total_sales']:,.0f}",
             f"{s['invoice_count']} invoices", SUCCESS),
            ("Total Received", f"Rs. {s['total_received']:,.0f}",
             f"Invoice + Payments", ACCENT),
            ("Receivable", f"Rs. {s['receivable']:,.0f}",
             "Baqi / Lena hai", WARN),
            ("Total Expenses", f"Rs. {s['total_expenses']:,.0f}",
             f"{s['expenses_count']} entries", DANGER),
        ]
        for i, (label, val, sub, color) in enumerate(cards):
            card = tk.Frame(cards_row, bg=color, width=250, height=110)
            card.grid(row=0, column=i, padx=8, pady=5)
            card.pack_propagate(False)
            tk.Label(card, text=label, bg=color, fg="white",
                     font=("Segoe UI", 10)).pack(pady=(15, 2))
            tk.Label(card, text=val, bg=color, fg="white",
                     font=("Segoe UI", 17, "bold")).pack()
            tk.Label(card, text=sub, bg=color, fg="#ecf0f1",
                     font=("Segoe UI", 8)).pack(pady=(2, 0))

        # Net Profit big card
        profit_color = SUCCESS if s['net_profit'] >= 0 else DANGER
        profit_card = tk.Frame(self.content, bg=profit_color, height=120)
        profit_card.pack(fill=tk.X, padx=20, pady=15)
        profit_card.pack_propagate(False)
        tk.Label(profit_card,
                 text="NET PROFIT" if s['net_profit'] >= 0 else "NET LOSS",
                 bg=profit_color, fg="white",
                 font=("Segoe UI", 12, "bold")).pack(pady=(15, 5))
        tk.Label(profit_card,
                 text=f"Rs. {abs(s['net_profit']):,.2f}",
                 bg=profit_color, fg="white",
                 font=("Segoe UI", 26, "bold")).pack()
        tk.Label(profit_card,
                 text="(Received − Expenses)",
                 bg=profit_color, fg="#ecf0f1",
                 font=("Segoe UI", 9)).pack(pady=(3, 0))

        # Detailed breakdown table
        tk.Label(self.content, text="Detailed Breakdown",
                 font=("Segoe UI", 12, "bold"), bg="white",
                 fg=PRIMARY).pack(anchor="w", padx=20, pady=(20, 5))

        breakdown = [
            ("Total Sales (Invoices)", s['total_sales'], SUCCESS),
            ("  └ From Invoices (Paid)", s['invoice_paid'], "#27ae60"),
            ("  └ From Payments", s['payments_total'], "#2980b9"),
            ("Total Received", s['total_received'], ACCENT),
            ("Receivable (Baqi)", s['receivable'], WARN),
            ("Total Expenses", s['total_expenses'], DANGER),
            ("Net Profit / Loss", s['net_profit'],
             SUCCESS if s['net_profit'] >= 0 else DANGER),
        ]
        for label, amount, color in breakdown:
            row = tk.Frame(self.content, bg="white")
            row.pack(fill=tk.X, padx=20, pady=3)
            tk.Label(row, text=label, bg="white", fg=PRIMARY,
                     font=("Segoe UI", 11)).pack(side=tk.LEFT)
            tk.Label(row, text=f"Rs. {amount:,.2f}", bg="white", fg=color,
                     font=("Segoe UI", 11, "bold")).pack(side=tk.RIGHT)

    # ==================================================
    # 2) CUSTOMER LEDGER
    # ==================================================
    def _render_customer_ledger(self, df, dt):
        rows = self.api.get_customer_ledger(date_from=df, date_to=dt)

        tk.Label(self.content, text="👥  Customer Ledger",
                 font=("Segoe UI", 16, "bold"), bg="white",
                 fg=PRIMARY).pack(pady=(15, 3), anchor="w", padx=20)
        tk.Label(self.content,
                 text=f"Showing: {len(rows)} customers",
                 font=("Segoe UI", 10, "italic"), bg="white",
                 fg="#7f8c8d").pack(anchor="w", padx=20, pady=(0, 10))

        if not rows:
            tk.Label(self.content, text="No customers found.",
                     font=("Segoe UI", 12), bg="white",
                     fg="#7f8c8d").pack(pady=30)
            return

        # Table
        cols = ("#", "Customer", "Contact", "Opening", "Sales", "Paid", "Balance")
        tree = ttk.Treeview(self.content, columns=cols, show="headings", height=18)
        widths = {"#": 40, "Customer": 250, "Contact": 150, "Opening": 110,
                  "Sales": 120, "Paid": 120, "Balance": 130}
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=widths[c],
                        anchor="center" if c != "Customer" else "w")

        tree.tag_configure("receivable", foreground="#27ae60")
        tree.tag_configure("payable", foreground="#c0392b")

        for i, r in enumerate(rows, start=1):
            bal = r["balance"]
            tag = ("receivable",) if bal >= 0 else ("payable",)
            tree.insert("", tk.END, values=(
                i, r["company_name"], r["contact_person"] or r["phone"] or "-",
                f"{r['opening']:,.2f}", f"{r['sales']:,.2f}",
                f"{r['paid']:,.2f}", f"Rs. {abs(bal):,.2f}"
            ), tags=tag)

        tree.pack(fill=tk.X, padx=20, pady=10)

        # Totals
        total_sales = sum(r["sales"] for r in rows)
        total_paid = sum(r["paid"] for r in rows)
        total_balance = sum(r["balance"] for r in rows)

        tot = tk.Frame(self.content, bg="#ecf0f1")
        tot.pack(fill=tk.X, padx=20, pady=15)
        tk.Label(tot, text=f"TOTAL:  Sales Rs. {total_sales:,.2f}  |  "
                           f"Paid Rs. {total_paid:,.2f}  |  "
                           f"Balance Rs. {total_balance:,.2f}",
                 bg="#ecf0f1", fg=PRIMARY,
                 font=("Segoe UI", 11, "bold")).pack(pady=10)

    # ==================================================
    # 3) INVOICES REPORT
    # ==================================================
    def _render_invoices(self, df, dt):
        rows = self.api.get_invoice_report(date_from=df, date_to=dt)

        tk.Label(self.content, text="🧾  Invoice Report",
                 font=("Segoe UI", 16, "bold"), bg="white",
                 fg=PRIMARY).pack(pady=(15, 3), anchor="w", padx=20)
        tk.Label(self.content,
                 text=f"Showing: {len(rows)} invoices",
                 font=("Segoe UI", 10, "italic"), bg="white",
                 fg="#7f8c8d").pack(anchor="w", padx=20, pady=(0, 10))

        if not rows:
            tk.Label(self.content, text="No invoices found in this range.",
                     font=("Segoe UI", 12), bg="white",
                     fg="#7f8c8d").pack(pady=30)
            return

        cols = ("#", "Invoice #", "Date", "Customer", "Total", "Paid", "Balance", "Status")
        tree = ttk.Treeview(self.content, columns=cols, show="headings", height=18)
        widths = {"#": 40, "Invoice #": 150, "Date": 95, "Customer": 220,
                  "Total": 110, "Paid": 100, "Balance": 110, "Status": 90}
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=widths[c],
                        anchor="center" if c not in ("Customer",) else "w")

        tree.tag_configure("final", foreground="#16a085")
        tree.tag_configure("draft", foreground="#7f8c8d")

        for i, r in enumerate(rows, start=1):
            bal = (r["total_amount"] or 0) - (r["paid_amount"] or 0)
            tag = ("final",) if r.get("status") == "final" else ("draft",)
            tree.insert("", tk.END, values=(
                i, r["invoice_no"], r["date"],
                r["customer_name"] or "-",
                f"Rs. {r['total_amount']:,.2f}",
                f"Rs. {r['paid_amount']:,.2f}",
                f"Rs. {bal:,.2f}",
                (r.get("status") or "draft").capitalize()
            ), tags=tag)

        tree.pack(fill=tk.X, padx=20, pady=10)

        total = sum(r["total_amount"] or 0 for r in rows)
        paid = sum(r["paid_amount"] or 0 for r in rows)
        tot = tk.Frame(self.content, bg="#ecf0f1")
        tot.pack(fill=tk.X, padx=20, pady=15)
        tk.Label(tot, text=f"TOTAL:  Invoices Rs. {total:,.2f}  |  "
                           f"Paid Rs. {paid:,.2f}  |  "
                           f"Balance Rs. {total - paid:,.2f}",
                 bg="#ecf0f1", fg=PRIMARY,
                 font=("Segoe UI", 11, "bold")).pack(pady=10)

    # ==================================================
    # 4) PAYMENTS REPORT
    # ==================================================
    def _render_payments(self, df, dt):
        rows, breakdown = self.api.get_payment_report(date_from=df, date_to=dt)

        tk.Label(self.content, text="💰  Payments Report (Wasooli)",
                 font=("Segoe UI", 16, "bold"), bg="white",
                 fg=PRIMARY).pack(pady=(15, 3), anchor="w", padx=20)
        tk.Label(self.content,
                 text=f"Showing: {len(rows)} payments",
                 font=("Segoe UI", 10, "italic"), bg="white",
                 fg="#7f8c8d").pack(anchor="w", padx=20, pady=(0, 10))

        # Method breakdown cards
        if breakdown:
            tk.Label(self.content, text="Method-wise Breakdown",
                     font=("Segoe UI", 12, "bold"), bg="white",
                     fg=PRIMARY).pack(anchor="w", padx=20, pady=(5, 5))
            bd_row = tk.Frame(self.content, bg="white")
            bd_row.pack(fill=tk.X, padx=20, pady=5)
            total_all = sum(breakdown.values())
            for method, amt in breakdown.items():
                pct = (amt / total_all * 100) if total_all else 0
                card = tk.Frame(bd_row, bg=ACCENT, width=200, height=80)
                card.pack(side=tk.LEFT, padx=5, pady=5)
                card.pack_propagate(False)
                tk.Label(card, text=method, bg=ACCENT, fg="white",
                         font=("Segoe UI", 10)).pack(pady=(8, 0))
                tk.Label(card, text=f"Rs. {amt:,.0f}", bg=ACCENT, fg="white",
                         font=("Segoe UI", 14, "bold")).pack()
                tk.Label(card, text=f"{pct:.1f}%", bg=ACCENT, fg="#ecf0f1",
                         font=("Segoe UI", 8)).pack()

        if not rows:
            tk.Label(self.content, text="No payments in this range.",
                     font=("Segoe UI", 12), bg="white",
                     fg="#7f8c8d").pack(pady=30)
            return

        cols = ("#", "Date", "Customer", "Amount", "Method", "Notes")
        tree = ttk.Treeview(self.content, columns=cols, show="headings", height=18)
        widths = {"#": 40, "Date": 95, "Customer": 250, "Amount": 120,
                  "Method": 130, "Notes": 250}
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=widths[c],
                        anchor="center" if c not in ("Customer", "Notes") else "w")

        for i, r in enumerate(rows, start=1):
            tree.insert("", tk.END, values=(
                i, r["date"], r["customer_name"] or "-",
                f"Rs. {r['amount']:,.2f}",
                r["payment_method"] or "Cash",
                r["notes"] or "-"
            ))

        tree.pack(fill=tk.X, padx=20, pady=10)

        total = sum(r["amount"] or 0 for r in rows)
        tot = tk.Frame(self.content, bg="#ecf0f1")
        tot.pack(fill=tk.X, padx=20, pady=15)
        tk.Label(tot, text=f"TOTAL RECEIVED:  Rs. {total:,.2f}",
                 bg="#ecf0f1", fg=PRIMARY,
                 font=("Segoe UI", 11, "bold")).pack(pady=10)

    # ==================================================
    # 5) EXPENSES REPORT
    # ==================================================
    def _render_expenses(self, df, dt):
        rows, breakdown = self.api.get_expense_report_range(date_from=df, date_to=dt)

        tk.Label(self.content, text="💸  Expense Report",
                 font=("Segoe UI", 16, "bold"), bg="white",
                 fg=PRIMARY).pack(pady=(15, 3), anchor="w", padx=20)
        tk.Label(self.content,
                 text=f"Showing: {len(rows)} expenses",
                 font=("Segoe UI", 10, "italic"), bg="white",
                 fg="#7f8c8d").pack(anchor="w", padx=20, pady=(0, 10))

        # Category breakdown
        if breakdown:
            tk.Label(self.content, text="Category-wise Breakdown",
                     font=("Segoe UI", 12, "bold"), bg="white",
                     fg=PRIMARY).pack(anchor="w", padx=20, pady=(5, 5))
            bd_row = tk.Frame(self.content, bg="white")
            bd_row.pack(fill=tk.X, padx=20, pady=5)
            for b in breakdown:
                card = tk.Frame(bd_row, bg=DANGER, width=170, height=80)
                card.pack(side=tk.LEFT, padx=5, pady=5)
                card.pack_propagate(False)
                tk.Label(card, text=b["category"] or "Other", bg=DANGER, fg="white",
                         font=("Segoe UI", 9)).pack(pady=(8, 0))
                tk.Label(card, text=f"Rs. {b['total']:,.0f}", bg=DANGER, fg="white",
                         font=("Segoe UI", 13, "bold")).pack()
                tk.Label(card, text=f"{b['count']} entries", bg=DANGER, fg="#ecf0f1",
                         font=("Segoe UI", 8)).pack()

        if not rows:
            tk.Label(self.content, text="No expenses in this range.",
                     font=("Segoe UI", 12), bg="white",
                     fg="#7f8c8d").pack(pady=30)
            return

        cols = ("#", "Date", "Category", "Description", "Amount")
        tree = ttk.Treeview(self.content, columns=cols, show="headings", height=18)
        widths = {"#": 40, "Date": 95, "Category": 130, "Description": 400,
                  "Amount": 130}
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=widths[c],
                        anchor="center" if c not in ("Description",) else "w")

        for i, r in enumerate(rows, start=1):
            tree.insert("", tk.END, values=(
                i, r["date"], r["category"] or "-",
                r["description"] or "-",
                f"Rs. {r['amount']:,.2f}"
            ))

        tree.pack(fill=tk.X, padx=20, pady=10)

        total = sum(r["amount"] or 0 for r in rows)
        tot = tk.Frame(self.content, bg="#ecf0f1")
        tot.pack(fill=tk.X, padx=20, pady=15)
        tk.Label(tot, text=f"TOTAL EXPENSES:  Rs. {total:,.2f}",
                 bg="#ecf0f1", fg=PRIMARY,
                 font=("Segoe UI", 11, "bold")).pack(pady=10)

    # ==================================================
    # EXPORT CSV
    # ==================================================
    def _export_csv(self):
        df = self.from_entry.get().strip()
        dt = self.to_entry.get().strip()

        fp = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile=f"{self.current_report}_report.csv")
        if not fp:
            return

        try:
            if self.current_report == "pl":
                s = self.api.get_reports_summary(date_from=df, date_to=dt)
                with open(fp, "w", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    w.writerow(["Report", "Value"])
                    for k, v in s.items():
                        w.writerow([k, v])
            elif self.current_report == "customer":
                rows = self.api.get_customer_ledger(date_from=df, date_to=dt)
                with open(fp, "w", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    w.writerow(["Customer", "Contact", "Opening", "Sales", "Paid", "Balance"])
                    for r in rows:
                        w.writerow([r["company_name"], r["contact_person"] or r["phone"],
                                    r["opening"], r["sales"], r["paid"], r["balance"]])
            elif self.current_report == "invoice":
                rows = self.api.get_invoice_report(date_from=df, date_to=dt)
                with open(fp, "w", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    w.writerow(["Invoice #", "Date", "Customer", "Total", "Paid", "Status"])
                    for r in rows:
                        w.writerow([r["invoice_no"], r["date"], r["customer_name"],
                                    r["total_amount"], r["paid_amount"], r.get("status")])
            elif self.current_report == "payment":
                rows, _ = self.api.get_payment_report(date_from=df, date_to=dt)
                with open(fp, "w", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    w.writerow(["Date", "Customer", "Amount", "Method", "Notes"])
                    for r in rows:
                        w.writerow([r["date"], r["customer_name"], r["amount"],
                                    r["payment_method"], r["notes"]])
            elif self.current_report == "expense":
                rows, _ = self.api.get_expense_report_range(date_from=df, date_to=dt)
                with open(fp, "w", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    w.writerow(["Date", "Category", "Description", "Amount"])
                    for r in rows:
                        w.writerow([r["date"], r["category"], r["description"], r["amount"]])

            messagebox.showinfo("Exported", f"CSV saved:\n{fp}")
        except Exception as e:
            messagebox.showerror("Export Error", str(e))