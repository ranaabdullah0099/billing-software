# expenses.py
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

PRIMARY = "#2c3e50"
ACCENT  = "#3498db"
SUCCESS = "#27ae60"
DANGER  = "#e74c3c"
WARN    = "#e67e22"
BG      = "#f5f6fa"


class ExpensesTab:
    """Expenses management tab — Add, Edit, Delete, Search."""

    CATEGORIES = ["Rent", "Salary", "Utilities", "Transport",
                  "Purchase", "Stationery", "Repair", "Other"]

    def __init__(self, parent, api, on_change=None):
        self.parent = parent
        self.api = api
        self.on_change = on_change or (lambda: None)
        self.frame = parent

        self.editing_expense_id = None
        self._build()
        self.refresh()

    # ==================================================
    # UI BUILD
    # ==================================================
    def _build(self):
        f = self.frame

        # ---------- FORM ----------
        self.exp_form = tk.LabelFrame(f, text="  Add New Expense  ",
                                      font=("Segoe UI", 11, "bold"),
                                      padx=15, pady=12, bg=BG, fg=PRIMARY)
        self.exp_form.pack(fill=tk.X, padx=15, pady=(10, 5))

        form = self.exp_form

        # Row 0: Date | Category | Amount
        tk.Label(form, text="Date", bg=BG, font=("Segoe UI", 10)).grid(
            row=0, column=0, sticky="w", pady=4)
        self.date_entry = tk.Entry(form, width=15, font=("Segoe UI", 10),
                                   relief=tk.SOLID, bd=1)
        self.date_entry.insert(0, datetime.now().strftime("%d-%m-%Y"))
        self.date_entry.grid(row=0, column=1, padx=(5, 20), pady=4, ipady=3)

        tk.Label(form, text="Category", bg=BG, font=("Segoe UI", 10)).grid(
            row=0, column=2, sticky="w", pady=4)
        self.category_combo = ttk.Combobox(form, values=self.CATEGORIES,
                                           width=20, state="readonly",
                                           font=("Segoe UI", 10))
        self.category_combo.set("Other")
        self.category_combo.grid(row=0, column=3, padx=(5, 20), pady=4)

        tk.Label(form, text="Amount *", bg=BG, font=("Segoe UI", 10)).grid(
            row=0, column=4, sticky="w", pady=4)
        self.amount_entry = tk.Entry(form, width=18, font=("Segoe UI", 10),
                                     relief=tk.SOLID, bd=1)
        self.amount_entry.grid(row=0, column=5, padx=(5, 0), pady=4, ipady=3)

        # Row 1: Description
        tk.Label(form, text="Expense Details *", bg=BG,
                 font=("Segoe UI", 10)).grid(row=1, column=0, sticky="w", pady=4)
        self.desc_entry = tk.Entry(form, width=90, font=("Segoe UI", 10),
                                   relief=tk.SOLID, bd=1)
        self.desc_entry.grid(row=1, column=1, columnspan=5, padx=(5, 0),
                             pady=4, ipady=3, sticky="w")

        # Buttons: Save | Delete | Clear
        btn_frame = tk.Frame(form, bg=BG)
        btn_frame.grid(row=2, column=0, columnspan=6, pady=(12, 0), sticky="w")

        self.btn_save = tk.Button(btn_frame, text="➕  Add Expense",
                                  bg=SUCCESS, fg="white",
                                  font=("Segoe UI", 10, "bold"), relief=tk.FLAT,
                                  padx=18, pady=6, cursor="hand2",
                                  command=self._save_expense)
        self.btn_save.pack(side=tk.LEFT, padx=(0, 10))

        tk.Button(btn_frame, text="🗑️  Delete Selected",
                  bg=DANGER, fg="white",
                  font=("Segoe UI", 10, "bold"), relief=tk.FLAT,
                  padx=18, pady=6, cursor="hand2",
                  command=self._delete_expense).pack(side=tk.LEFT, padx=(0, 10))

        tk.Button(btn_frame, text="🧹  Clear Form",
                  bg="#95a5a6", fg="white",
                  font=("Segoe UI", 10, "bold"), relief=tk.FLAT,
                  padx=18, pady=6, cursor="hand2",
                  command=self._clear_form).pack(side=tk.LEFT)

        # ---------- TOOLBAR (Search + Refresh + Total) ----------
        toolbar = tk.Frame(f, bg=BG)
        toolbar.pack(fill=tk.X, padx=15, pady=(10, 0))

        tk.Label(toolbar, text="🔍 Search:", bg=BG,
                 font=("Segoe UI", 10)).pack(side=tk.LEFT)
        self.search_entry = tk.Entry(toolbar, width=30,
                                     font=("Segoe UI", 10), relief=tk.SOLID, bd=1)
        self.search_entry.pack(side=tk.LEFT, padx=5, ipady=2)
        self.search_entry.bind("<KeyRelease>", lambda e: self._load_expenses())

        tk.Button(toolbar, text="🔄  Refresh", bg=ACCENT, fg="white",
                  font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=12, pady=4,
                  cursor="hand2", command=self.refresh).pack(side=tk.RIGHT, padx=3)

        self.total_label = tk.Label(toolbar, text="Total: Rs. 0.00",
                                    bg=BG, font=("Segoe UI", 11, "bold"),
                                    fg=DANGER)
        self.total_label.pack(side=tk.RIGHT, padx=15)

        # ---------- TABLE ----------
        tree_frame = tk.Frame(f, bg=BG)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=10)

        cols = ("ID", "Date", "Category", "Details", "Amount")
        self.tree = ttk.Treeview(tree_frame, columns=cols, show="headings",
                                 height=15)
        widths = {"ID": 50, "Date": 110, "Category": 150,
                  "Details": 450, "Amount": 140}
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=widths[c],
                             anchor="center" if c in ("ID", "Date", "Amount") else "w")

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        # Double-click -> edit
        self.tree.bind("<Double-1>", self._on_double_click)

        # Hint
        tk.Label(f,
                 text="Tip: Double-click a row to load it into the form for editing. "
                      "Select a row then Delete Selected.",
                 bg=BG, fg="#7f8c8d", font=("Segoe UI", 9)).pack(pady=(0, 10))

    # ==================================================
    # DATA LOAD
    # ==================================================
    def refresh(self):
        self._load_expenses()

    def _load_expenses(self):
        for r in self.tree.get_children():
            self.tree.delete(r)
        search = self.search_entry.get().strip()
        expenses = self.api.get_expenses(search=search)
        total = 0
        for e in expenses:
            total += e["amount"] or 0
            self.tree.insert(
                "", tk.END, iid=str(e["id"]),
                values=(
                    e["id"], e["date"], e["category"] or "-",
                    e["description"] or "-",
                    f"Rs. {e['amount']:,.2f}"
                ))
        self.total_label.config(text=f"Total: Rs. {total:,.2f}")

    # ==================================================
    # ACTIONS
    # ==================================================
    def _save_expense(self):
        """Save new OR update existing."""
        desc = self.desc_entry.get().strip()
        if not desc:
            messagebox.showwarning("Missing", "Expense details required")
            return
        try:
            amount = float(self.amount_entry.get())
        except ValueError:
            messagebox.showwarning("Invalid Amount", "Enter a valid amount")
            return
        if amount <= 0:
            messagebox.showwarning("Invalid Amount", "Amount must be > 0")
            return

        date = self.date_entry.get().strip() or datetime.now().strftime("%d-%m-%Y")
        category = self.category_combo.get() or "Other"

        try:
            if self.editing_expense_id is None:
                self.api.add_expense(category, desc, amount, date=date)
                messagebox.showinfo("Success", "Expense added successfully!")
            else:
                self.api.update_expense(
                    self.editing_expense_id,
                    category=category, description=desc,
                    amount=amount, date=date)
                messagebox.showinfo("Updated", "Expense updated successfully!")

            self._clear_form()
            self._load_expenses()
            self.on_change()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _clear_form(self):
        self.date_entry.delete(0, tk.END)
        self.date_entry.insert(0, datetime.now().strftime("%d-%m-%Y"))
        self.category_combo.set("Other")
        self.amount_entry.delete(0, tk.END)
        self.desc_entry.delete(0, tk.END)
        self.editing_expense_id = None
        self.exp_form.config(text="  Add New Expense  ")
        self.btn_save.config(text="➕  Add Expense", bg=SUCCESS)

    def _on_double_click(self, event):
        sel = self.tree.selection()
        if not sel:
            return
        try:
            eid = int(sel[0])
        except (ValueError, IndexError):
            return
        exp = self.api.get_expense(eid)
        if not exp:
            return

        self.date_entry.delete(0, tk.END)
        self.date_entry.insert(0, exp["date"] or "")
        cat = exp["category"] or "Other"
        if cat not in self.CATEGORIES:
            self.category_combo.set("Other")
        else:
            self.category_combo.set(cat)
        self.amount_entry.delete(0, tk.END)
        self.amount_entry.insert(0, str(exp["amount"] or 0))
        self.desc_entry.delete(0, tk.END)
        self.desc_entry.insert(0, exp["description"] or "")

        self.editing_expense_id = eid
        self.exp_form.config(text=f"  ✏️  Editing Expense #{eid}  ")
        self.btn_save.config(text="💾  Update Expense", bg=ACCENT)

    def _delete_expense(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("No Selection", "Select an expense row first")
            return
        try:
            eid = int(sel[0])
        except (ValueError, IndexError):
            return
        exp = self.api.get_expense(eid)
        if not exp:
            messagebox.showerror("Error", "Expense not found")
            return

        confirm = messagebox.askyesno(
            "Confirm Delete",
            f"Delete this expense?\n\n"
            f"  Date: {exp['date']}\n"
            f"  Category: {exp['category']}\n"
            f"  Details: {exp['description']}\n"
            f"  Amount: Rs. {exp['amount']:,.2f}\n\n"
            f"This action cannot be undone."
        )
        if not confirm:
            return

        try:
            self.api.delete_expense(eid)
            messagebox.showinfo("Deleted", "Expense deleted!")
            if self.editing_expense_id == eid:
                self._clear_form()
            self._load_expenses()
            self.on_change()
        except Exception as e:
            messagebox.showerror("Error", str(e))