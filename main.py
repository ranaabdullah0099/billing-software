# main.py
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from client import BillingClient
from payments import PaymentsTab
from products import ProductsTab
from invoices import InvoicesTab
from expenses import ExpensesTab
from reports import ReportsTab
from company_ledger import CompanyLedgerTab


# ---- Theme colors ----
PRIMARY = "#2c3e50"
ACCENT  = "#3498db"
SUCCESS = "#27ae60"
DANGER  = "#e74c3c"
WARN    = "#e67e22"
BG      = "#f5f6fa"


class BillingApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Billing Software — Professional Edition")
        self.root.geometry("1250x720")
        self.root.configure(bg=BG)

        self.api = BillingClient()
        self.invoice_items = []
        self.editing_customer_id = None
        self.payments_tab = None
        self.products_tab = None
        self.invoices_tab = None
        self.expenses_tab = None
        self.reports_tab = None
        self.company_ledger_tab = None

        self._setup_style()
        self._build_ui()
        self._refresh_all()

    def _setup_style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Treeview", rowheight=28, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"),
                        background=PRIMARY, foreground="white")
        style.map("Treeview.Heading", background=[("active", ACCENT)])
        style.configure("TNotebook.Tab", padding=[14, 8], font=("Segoe UI", 10, "bold"))
        style.configure("TCombobox", padding=4)

    def _build_ui(self):
        header = tk.Frame(self.root, bg=PRIMARY, height=60)
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        tk.Label(header, text="💼  BILLING & ACCOUNTS MANAGEMENT",
                 font=("Segoe UI", 18, "bold"), bg=PRIMARY, fg="white").pack(
                     side=tk.LEFT, padx=20, pady=12)
        tk.Label(header, text="Professional Edition",
                 font=("Segoe UI", 10), bg=PRIMARY, fg="#bdc3c7").pack(
                     side=tk.RIGHT, padx=20)

        self.nb = ttk.Notebook(self.root)
        self.nb.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.tab_dash = ttk.Frame(self.nb)
        self.tab_cust = ttk.Frame(self.nb)
        self.tab_prod = ttk.Frame(self.nb)
        self.tab_inv = ttk.Frame(self.nb)
        self.tab_pay = ttk.Frame(self.nb)
        self.tab_exp = ttk.Frame(self.nb)
        self.tab_rep = ttk.Frame(self.nb)
        self.tab_ledger = ttk.Frame(self.nb)

        self.nb.add(self.tab_dash, text="🏠 Dashboard")
        self.nb.add(self.tab_cust, text="👥 Customers")
        self.nb.add(self.tab_prod, text="📦 Products")
        self.nb.add(self.tab_inv, text="🧾 Invoice")
        self.nb.add(self.tab_pay, text="💰 Customer Payments")
        self.nb.add(self.tab_exp, text="💸 Expenses")
        self.nb.add(self.tab_rep, text="📊 Reports")
        self.nb.add(self.tab_ledger, text="🏢 Company Ledger")

        self._build_dashboard()
        self._build_customers()

        self.products_tab = ProductsTab(
            self.tab_prod, self.api, on_change=self._on_product_change)
        self.invoices_tab = InvoicesTab(
            self.tab_inv, self.api, on_change=self._on_invoice_change)
        self.payments_tab = PaymentsTab(
            self.tab_pay, self.api, on_change=self._on_payment_change)
        self.expenses_tab = ExpensesTab(
            self.tab_exp, self.api, on_change=self._on_expense_change)
        self.reports_tab = ReportsTab(
            self.tab_rep, self.api, on_change=self._on_report_change)
        self.company_ledger_tab = CompanyLedgerTab(
            self.tab_ledger, self.api, on_change=self._on_ledger_change)

    def _on_product_change(self):
        pass

    def _on_invoice_change(self):
        self._load_customers()
        self._refresh_dashboard()
        if self.payments_tab:
            self.payments_tab.refresh()
        if self.company_ledger_tab:
            self.company_ledger_tab.refresh()

    def _on_payment_change(self):
        self._load_customers()
        self._refresh_dashboard()
        if self.company_ledger_tab:
            self.company_ledger_tab.refresh()

    def _on_expense_change(self):
        self._refresh_dashboard()

    def _on_report_change(self):
        pass

    def _on_ledger_change(self):
        pass

    # ==================================================
    # DASHBOARD
    # ==================================================
    def _build_dashboard(self):
        f = self.tab_dash
        tk.Label(f, text="Dashboard Overview", font=("Segoe UI", 16, "bold"),
                 bg=BG).pack(pady=15)
        self.dash_frame = tk.Frame(f, bg=BG)
        self.dash_frame.pack(pady=10)

    def _refresh_dashboard(self):
        for w in self.dash_frame.winfo_children():
            w.destroy()
        s = self.api.get_dashboard_summary()
        cards = [
            ("Total Sales", f"Rs. {s['total_sales']:,.0f}", SUCCESS),
            ("Total Received", f"Rs. {s['total_received']:,.0f}", ACCENT),
            ("Receivable", f"Rs. {s['receivable']:,.0f}", WARN),
            ("Total Expenses", f"Rs. {s['total_expenses']:,.0f}", DANGER),
            ("Net Profit", f"Rs. {s['net_profit']:,.0f}", "#16a085"),
        ]
        for i, (label, val, color) in enumerate(cards):
            card = tk.Frame(self.dash_frame, bg=color, width=210, height=110)
            card.grid(row=0, column=i, padx=10, pady=10)
            card.pack_propagate(False)
            tk.Label(card, text=label, bg=color, fg="white",
                     font=("Segoe UI", 10)).pack(pady=(18, 5))
            tk.Label(card, text=val, bg=color, fg="white",
                     font=("Segoe UI", 15, "bold")).pack()

    # ==================================================
    # CUSTOMERS
    # ==================================================
    def _build_customers(self):
        f = self.tab_cust

        self.cust_form = tk.LabelFrame(f, text="  Add New Customer  ",
                                       font=("Segoe UI", 11, "bold"),
                                       padx=15, pady=12, bg=BG, fg=PRIMARY)
        self.cust_form.pack(fill=tk.X, padx=15, pady=(10, 5))

        form = self.cust_form

        tk.Label(form, text="Company Name *", bg=BG, font=("Segoe UI", 10)).grid(
            row=0, column=0, sticky="w", pady=4)
        self.c_company = tk.Entry(form, width=30, font=("Segoe UI", 10),
                                  relief=tk.SOLID, bd=1)
        self.c_company.grid(row=0, column=1, padx=(5, 20), pady=4, ipady=3)

        tk.Label(form, text="Contact Person", bg=BG, font=("Segoe UI", 10)).grid(
            row=0, column=2, sticky="w", pady=4)
        self.c_contact = tk.Entry(form, width=25, font=("Segoe UI", 10),
                                  relief=tk.SOLID, bd=1)
        self.c_contact.grid(row=0, column=3, padx=(5, 20), pady=4, ipady=3)

        tk.Label(form, text="Phone No", bg=BG, font=("Segoe UI", 10)).grid(
            row=0, column=4, sticky="w", pady=4)
        self.c_phone = tk.Entry(form, width=20, font=("Segoe UI", 10),
                                relief=tk.SOLID, bd=1)
        self.c_phone.grid(row=0, column=5, padx=(5, 0), pady=4, ipady=3)

        tk.Label(form, text="Address", bg=BG, font=("Segoe UI", 10)).grid(
            row=1, column=0, sticky="w", pady=4)
        self.c_addr = tk.Entry(form, width=30, font=("Segoe UI", 10),
                               relief=tk.SOLID, bd=1)
        self.c_addr.grid(row=1, column=1, padx=(5, 20), pady=4, ipady=3)

        tk.Label(form, text="Opening Balance", bg=BG, font=("Segoe UI", 10)).grid(
            row=1, column=2, sticky="w", pady=4)
        self.c_open = tk.Entry(form, width=25, font=("Segoe UI", 10),
                               relief=tk.SOLID, bd=1)
        self.c_open.insert(0, "0")
        self.c_open.grid(row=1, column=3, padx=(5, 20), pady=4, ipady=3)

        tk.Label(form, text="Balance Type", bg=BG, font=("Segoe UI", 10)).grid(
            row=1, column=4, sticky="w", pady=4)
        self.c_btype = ttk.Combobox(form,
                                    values=["Receivable (Lena Hai)", "Payable (Dena Hai)"],
                                    width=20, state="readonly", font=("Segoe UI", 10))
        self.c_btype.set("Receivable (Lena Hai)")
        self.c_btype.grid(row=1, column=5, padx=(5, 0), pady=4)

        btn_frame = tk.Frame(form, bg=BG)
        btn_frame.grid(row=2, column=0, columnspan=6, pady=(12, 0), sticky="w")

        self.btn_save = tk.Button(btn_frame, text="➕  Add Customer", bg=SUCCESS, fg="white",
                                  font=("Segoe UI", 10, "bold"), relief=tk.FLAT,
                                  padx=18, pady=6, cursor="hand2",
                                  command=self._save_customer)
        self.btn_save.pack(side=tk.LEFT, padx=(0, 10))

        tk.Button(btn_frame, text="✅  Mark Active", bg="#16a085", fg="white",
                  font=("Segoe UI", 10, "bold"), relief=tk.FLAT, padx=18, pady=6,
                  cursor="hand2",
                  command=lambda: self._set_selected_status("active")).pack(side=tk.LEFT, padx=(0, 10))

        tk.Button(btn_frame, text="⛔  Mark Inactive", bg=WARN, fg="white",
                  font=("Segoe UI", 10, "bold"), relief=tk.FLAT, padx=18, pady=6,
                  cursor="hand2",
                  command=lambda: self._set_selected_status("inactive")).pack(side=tk.LEFT, padx=(0, 10))

        tk.Button(btn_frame, text="🧹  Clear Form", bg="#95a5a6", fg="white",
                  font=("Segoe UI", 10, "bold"), relief=tk.FLAT, padx=18, pady=6,
                  cursor="hand2", command=self._clear_customer_form).pack(side=tk.LEFT)

        toolbar = tk.Frame(f, bg=BG)
        toolbar.pack(fill=tk.X, padx=15, pady=(10, 0))

        tk.Label(toolbar, text="🔍 Search:", bg=BG, font=("Segoe UI", 10)).pack(side=tk.LEFT)
        self.cust_search = tk.Entry(toolbar, width=28, font=("Segoe UI", 10),
                                    relief=tk.SOLID, bd=1)
        self.cust_search.pack(side=tk.LEFT, padx=5, ipady=2)
        self.cust_search.bind("<KeyRelease>", lambda e: self._load_customers())

        self.show_inactive_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(toolbar, text="Show Inactive Customers",
                        variable=self.show_inactive_var,
                        command=self._load_customers).pack(side=tk.LEFT, padx=15)

        tk.Button(toolbar, text="📥 Import CSV", bg=ACCENT, fg="white",
                  font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=12, pady=4,
                  cursor="hand2", command=self._import_customers).pack(side=tk.RIGHT, padx=3)
        tk.Button(toolbar, text="📤 Export CSV", bg="#8e44ad", fg="white",
                  font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=12, pady=4,
                  cursor="hand2", command=self._export_customers).pack(side=tk.RIGHT, padx=3)

        tree_frame = tk.Frame(f, bg=BG)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=10)

        cols = ("ID", "Company", "Contact", "Phone", "Opening", "Type", "Net Balance", "Status")
        self.cust_tree = ttk.Treeview(tree_frame, columns=cols, show="headings", height=14)
        widths = {"ID": 50, "Company": 220, "Contact": 150, "Phone": 130,
                  "Opening": 100, "Type": 100, "Net Balance": 130, "Status": 100}
        for c in cols:
            self.cust_tree.heading(c, text=c)
            self.cust_tree.column(c, width=widths[c],
                                  anchor="center" if c in ("ID", "Status", "Type") else "w")

        self.cust_tree.tag_configure("inactive", foreground="#95a5a6")
        self.cust_tree.tag_configure("payable", foreground="#c0392b")
        self.cust_tree.tag_configure("receivable", foreground="#27ae60")

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.cust_tree.yview)
        self.cust_tree.configure(yscrollcommand=vsb.set)
        self.cust_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        self.cust_tree.bind("<Double-1>", self._on_customer_double_click)

        action_bar = tk.Frame(f, bg=BG)
        action_bar.pack(fill=tk.X, padx=15, pady=(0, 10))

        tk.Button(action_bar, text="🗑️  Delete Selected", bg=DANGER, fg="white",
                  font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=14, pady=5,
                  cursor="hand2", command=self._delete_customer).pack(side=tk.LEFT, padx=3)

        tk.Label(action_bar,
                 text="(Double-click a row to load it into the form for editing. "
                      "Single-click a row, then use Mark Active/Inactive buttons above.)",
                 bg=BG, fg="#7f8c8d", font=("Segoe UI", 9)).pack(side=tk.LEFT, padx=10)

    def _save_customer(self):
        btype_raw = self.c_btype.get()
        btype = "payable" if "Payable" in btype_raw else "receivable"

        try:
            if self.editing_customer_id is None:
                self.api.add_customer(
                    company_name=self.c_company.get(),
                    contact_person=self.c_contact.get(),
                    phone=self.c_phone.get(),
                    address=self.c_addr.get(),
                    opening_balance=float(self.c_open.get() or 0),
                    balance_type=btype
                )
                messagebox.showinfo("Success", "Customer added successfully!")
            else:
                self.api.update_customer(
                    self.editing_customer_id,
                    company_name=self.c_company.get(),
                    contact_person=self.c_contact.get(),
                    phone=self.c_phone.get(),
                    address=self.c_addr.get(),
                    opening_balance=float(self.c_open.get() or 0),
                    balance_type=btype
                )
                messagebox.showinfo("Updated", "Customer updated successfully!")

            self._clear_customer_form()
            self._load_customers()
            self._refresh_dashboard()
            if self.payments_tab:
                self.payments_tab.refresh()
            if self.company_ledger_tab:
                self.company_ledger_tab.refresh()
        except ValueError as e:
            messagebox.showwarning("Not Saved", str(e))
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _clear_customer_form(self):
        for e in (self.c_company, self.c_contact, self.c_phone, self.c_addr):
            e.delete(0, tk.END)
        self.c_open.delete(0, tk.END)
        self.c_open.insert(0, "0")
        self.c_btype.set("Receivable (Lena Hai)")
        self.editing_customer_id = None
        self.cust_form.config(text="  Add New Customer  ")
        self.btn_save.config(text="➕  Add Customer", bg=SUCCESS)

    def _on_customer_double_click(self, event):
        sel = self.cust_tree.selection()
        if not sel:
            return
        try:
            cid = int(sel[0])
        except (ValueError, IndexError):
            return
        customer = self.api.get_customer(cid)
        if not customer:
            return

        self.c_company.delete(0, tk.END)
        self.c_company.insert(0, customer["company_name"] or "")
        self.c_contact.delete(0, tk.END)
        self.c_contact.insert(0, customer["contact_person"] or "")
        self.c_phone.delete(0, tk.END)
        self.c_phone.insert(0, customer["phone"] or "")
        self.c_addr.delete(0, tk.END)
        self.c_addr.insert(0, customer["address"] or "")
        self.c_open.delete(0, tk.END)
        self.c_open.insert(0, str(customer["opening_balance"] or 0))
        self.c_btype.set("Payable (Dena Hai)" if customer["balance_type"] == "payable"
                         else "Receivable (Lena Hai)")

        self.editing_customer_id = cid
        self.cust_form.config(text=f"  ✏️  Editing: {customer['company_name']}  ")
        self.btn_save.config(text="💾  Save Changes", bg=ACCENT)

    def _set_selected_status(self, new_status):
        sel = self.cust_tree.selection()
        if not sel:
            messagebox.showwarning("No Selection", "Select a customer row first")
            return
        try:
            cid = int(sel[0])
        except (ValueError, IndexError):
            messagebox.showerror("Error", "Invalid selection")
            return
        try:
            self.api.set_customer_status(cid, new_status)
            messagebox.showinfo("Status Updated",
                                f"Customer marked as {new_status.upper()}")
            self._load_customers()
            if self.payments_tab:
                self.payments_tab.refresh()
            if self.company_ledger_tab:
                self.company_ledger_tab.refresh()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _delete_customer(self):
        sel = self.cust_tree.selection()
        if not sel:
            messagebox.showwarning("No Selection", "Select a customer row first")
            return
        try:
            cid = int(sel[0])
        except (ValueError, IndexError):
            messagebox.showerror("Error", "Invalid selection")
            return
        customer = self.api.get_customer(cid)
        if not customer:
            messagebox.showerror("Error", "Customer not found")
            return

        confirm = messagebox.askyesno(
            "Confirm Delete",
            f"Delete customer:\n\n"
            f"  {customer['company_name']}\n"
            f"  {customer['contact_person'] or '-'}\n"
            f"  {customer['phone'] or '-'}\n\n"
            f"This action cannot be undone. Continue?"
        )
        if not confirm:
            return

        try:
            self.api.delete_customer(cid)
            messagebox.showinfo("Deleted", "Customer deleted successfully!")
            if self.editing_customer_id == cid:
                self._clear_customer_form()
            self._load_customers()
            self._refresh_dashboard()
            if self.payments_tab:
                self.payments_tab.refresh()
            if self.company_ledger_tab:
                self.company_ledger_tab.refresh()
        except Exception as e:
            messagebox.showerror("Cannot Delete", str(e))

    def _load_customers(self):
        for r in self.cust_tree.get_children():
            self.cust_tree.delete(r)
        include_inactive = self.show_inactive_var.get()
        search = self.cust_search.get().strip()
        customers = self.api.get_customers(include_inactive=include_inactive, search=search)
        for c in customers:
            net = c["net_balance"]
            type_label = "Payable" if net < 0 else "Receivable"
            status = c["status"].capitalize()
            tags = []
            if c["status"] == "inactive":
                tags.append("inactive")
            tags.append("payable" if net < 0 else "receivable")

            self.cust_tree.insert(
                "", tk.END,
                iid=str(c["id"]),
                values=(
                    c["id"], c["company_name"], c["contact_person"] or "-",
                    c["phone"] or "-", f"{c['opening_balance']:.2f}",
                    type_label, f"Rs. {abs(net):,.2f}", status
                ),
                tags=tuple(tags)
            )

    def _export_customers(self):
        fp = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="customers_export.csv"
        )
        if not fp:
            return
        try:
            n = self.api.export_customers_csv(fp, include_inactive=True)
            messagebox.showinfo("Exported", f"{n} customers exported to:\n{fp}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _import_customers(self):
        fp = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")])
        if not fp:
            return
        try:
            added, skipped, errors = self.api.import_customers_csv(fp)
            msg = f"Added: {added}\nSkipped: {skipped}"
            if errors:
                msg += f"\nErrors: {len(errors)}\n" + "\n".join(errors[:5])
            messagebox.showinfo("Import Complete", msg)
            self._load_customers()
            self._refresh_dashboard()
            if self.payments_tab:
                self.payments_tab.refresh()
            if self.company_ledger_tab:
                self.company_ledger_tab.refresh()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    # ==================================================
    # REFRESH ALL
    # ==================================================
    def _refresh_all(self):
        self._load_customers()
        self._refresh_dashboard()
        if self.products_tab:
            self.products_tab.refresh()
        if self.invoices_tab:
            self.invoices_tab.refresh()
        if self.payments_tab:
            self.payments_tab.refresh()
        if self.expenses_tab:
            self.expenses_tab.refresh()
        if self.reports_tab:
            self.reports_tab.refresh()
        if self.company_ledger_tab:
            self.company_ledger_tab.refresh()


if __name__ == "__main__":
    root = tk.Tk()
    app = BillingApp(root)
    root.mainloop()