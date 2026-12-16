# payments.py
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

PRIMARY = "#2c3e50"
ACCENT  = "#3498db"
SUCCESS = "#27ae60"
DANGER  = "#e74c3c"
WARN    = "#e67e22"
BG      = "#f5f6fa"


class PaymentsTab:
    def __init__(self, parent, api, on_change=None):
        self.parent = parent
        self.api = api
        self.on_change = on_change or (lambda: None)
        self.frame = parent
        self.editing_payment_id = None
        self._build()
        self.refresh()

    def _build(self):
        f = self.frame

        # ---------- FORM ----------
        self.pay_form = tk.LabelFrame(f, text="  Record Customer Payment  ",
                                      font=("Segoe UI", 11, "bold"),
                                      padx=15, pady=12, bg=BG, fg=PRIMARY)
        self.pay_form.pack(fill=tk.X, padx=15, pady=(10, 5))

        form = self.pay_form

        tk.Label(form, text="Customer *", bg=BG, font=("Segoe UI", 10)).grid(
            row=0, column=0, sticky="w", pady=4)
        self.customer = ttk.Combobox(form, width=32, state="readonly",
                                     font=("Segoe UI", 10))
        self.customer.grid(row=0, column=1, padx=(5, 15), pady=4)
        self.customer.bind("<<ComboboxSelected>>", self._on_customer_selected)

        self.balance_label = tk.Label(form, text="Balance: —",
                                      bg=BG, font=("Segoe UI", 10, "bold"),
                                      fg=PRIMARY)
        self.balance_label.grid(row=0, column=2, columnspan=3, sticky="w", pady=4)

        tk.Label(form, text="Amount *", bg=BG, font=("Segoe UI", 10)).grid(
            row=1, column=0, sticky="w", pady=4)
        self.amount = tk.Entry(form, width=18, font=("Segoe UI", 10),
                               relief=tk.SOLID, bd=1)
        self.amount.grid(row=1, column=1, padx=(5, 15), pady=4, ipady=3, sticky="w")

        tk.Label(form, text="Posted Date", bg=BG, font=("Segoe UI", 10)).grid(
            row=1, column=2, sticky="w", pady=4)
        self.date = tk.Entry(form, width=15, font=("Segoe UI", 10),
                             relief=tk.SOLID, bd=1)
        self.date.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.date.grid(row=1, column=3, padx=(5, 15), pady=4, ipady=3, sticky="w")

        tk.Label(form, text="Payment Method", bg=BG, font=("Segoe UI", 10)).grid(
            row=1, column=4, sticky="w", pady=4)
        self.method = ttk.Combobox(form,
                                   values=["Cash", "Bank Transfer", "Cheque",
                                           "Online", "Other"],
                                   width=18, state="readonly", font=("Segoe UI", 10))
        self.method.set("Cash")
        self.method.grid(row=1, column=5, padx=(5, 0), pady=4)

        tk.Label(form, text="Notes", bg=BG, font=("Segoe UI", 10)).grid(
            row=2, column=0, sticky="w", pady=4)
        self.notes = tk.Entry(form, width=75, font=("Segoe UI", 10),
                              relief=tk.SOLID, bd=1)
        self.notes.grid(row=2, column=1, columnspan=5, padx=(5, 0), pady=4,
                        ipady=3, sticky="w")

        # ---------- Form buttons: Save | Delete | Clear ----------
        btn_frame = tk.Frame(form, bg=BG)
        btn_frame.grid(row=3, column=0, columnspan=6, pady=(12, 0), sticky="w")

        self.btn_save = tk.Button(btn_frame, text="💵  Record Payment",
                                  bg=SUCCESS, fg="white",
                                  font=("Segoe UI", 10, "bold"), relief=tk.FLAT,
                                  padx=18, pady=6, cursor="hand2",
                                  command=self._save_payment)
        self.btn_save.pack(side=tk.LEFT, padx=(0, 10))

        tk.Button(btn_frame, text="🗑️  Delete Selected",
                  bg=DANGER, fg="white",
                  font=("Segoe UI", 10, "bold"), relief=tk.FLAT,
                  padx=18, pady=6, cursor="hand2",
                  command=self._delete_payment).pack(side=tk.LEFT, padx=(0, 10))

        tk.Button(btn_frame, text="🧹  Clear Form", bg="#95a5a6", fg="white",
                  font=("Segoe UI", 10, "bold"), relief=tk.FLAT, padx=18, pady=6,
                  cursor="hand2", command=self._clear_form).pack(side=tk.LEFT)

        # ---------- PAYMENTS TABLE ----------
        tree_frame = tk.Frame(f, bg=BG)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=10)

        cols = ("ID", "Date", "Customer", "Amount", "Method", "Notes")
        self.tree = ttk.Treeview(tree_frame, columns=cols, show="headings", height=14)
        widths = {"ID": 50, "Date": 110, "Customer": 250, "Amount": 130,
                  "Method": 130, "Notes": 300}
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=widths[c],
                             anchor="center" if c in ("ID", "Date", "Amount", "Method") else "w")

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<Double-1>", self._on_double_click)

        # ---------- Footer hint ----------
        hint = tk.Label(f,
                        text="Tip: Double-click a row to EDIT. "
                             "Select a row then Delete Selected. "
                             "Balance turant update hota hai.",
                        bg=BG, fg="#7f8c8d", font=("Segoe UI", 9))
        hint.pack(pady=(0, 10))

    # ==================================================
    # DATA
    # ==================================================
    def refresh(self):
        self._load_customers()
        self._load_payments()

    def _load_customers(self):
        customers = self.api.get_customers(include_inactive=False)
        self.customer["values"] = [
            f"{c['id']} - {c['company_name']}" for c in customers
        ]

    def _load_payments(self):
        for r in self.tree.get_children():
            self.tree.delete(r)
        for p in self.api.get_payments():
            self.tree.insert(
                "", tk.END, iid=str(p["id"]),
                values=(p["id"], p["date"], p["customer_name"] or "-",
                        f"Rs. {p['amount']:,.2f}",
                        p.get("payment_method") or "Cash",
                        p["notes"] or "-")
            )

    # ==================================================
    # ACTIONS
    # ==================================================
    def _on_customer_selected(self, event):
        self._update_balance_for_selected()

    def _update_balance_for_selected(self):
        sel = self.customer.get()
        if not sel:
            return
        try:
            cid = int(sel.split(" - ")[0])
        except (ValueError, IndexError):
            return
        net = self.api.get_customer_balance(cid)
        sign = "RECEIVABLE (Lena hai)" if net >= 0 else "PAYABLE (Dena hai)"
        color = SUCCESS if net >= 0 else DANGER
        self.balance_label.config(
            text=f"Balance: Rs. {abs(net):,.2f}  •  {sign}", fg=color)

    def _save_payment(self):
        if not self.customer.get():
            messagebox.showwarning("Missing", "Select a customer first")
            return
        try:
            cid = int(self.customer.get().split(" - ")[0])
        except (ValueError, IndexError):
            messagebox.showerror("Error", "Invalid customer selection")
            return
        try:
            amount = float(self.amount.get())
        except ValueError:
            messagebox.showwarning("Invalid Amount", "Please enter a valid number")
            return

        date = self.date.get().strip() or datetime.now().strftime("%Y-%m-%d")
        method = self.method.get() or "Cash"
        notes = self.notes.get().strip()

        try:
            if self.editing_payment_id is None:
                self.api.add_payment(cid, amount, date=date,
                                     payment_method=method, notes=notes)
                messagebox.showinfo("Success", f"Payment of Rs. {amount:,.2f} recorded!")
            else:
                self.api.update_payment(
                    self.editing_payment_id,
                    customer_id=cid, amount=amount, date=date,
                    payment_method=method, notes=notes)
                messagebox.showinfo("Updated", "Payment updated successfully!")

            self._clear_form()
            self._load_payments()
            self.on_change()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _clear_form(self):
        self.customer.set("")
        self.balance_label.config(text="Balance: —", fg=PRIMARY)
        self.amount.delete(0, tk.END)
        self.date.delete(0, tk.END)
        self.date.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.method.set("Cash")
        self.notes.delete(0, tk.END)
        self.editing_payment_id = None
        self.pay_form.config(text="  Record Customer Payment  ")
        self.btn_save.config(text="💵  Record Payment", bg=SUCCESS)

    def _on_double_click(self, event):
        sel = self.tree.selection()
        if not sel:
            return
        try:
            pid = int(sel[0])
        except (ValueError, IndexError):
            return
        payment = self.api.get_payment(pid)
        if not payment:
            return

        customer_str = f"{payment['customer_id']} - "
        for v in self.customer["values"]:
            if v.startswith(customer_str):
                self.customer.set(v)
                break

        self.amount.delete(0, tk.END)
        self.amount.insert(0, str(payment["amount"]))

        self.date.delete(0, tk.END)
        self.date.insert(0, payment["date"] or datetime.now().strftime("%Y-%m-%d"))

        self.method.set(payment.get("payment_method") or "Cash")

        self.notes.delete(0, tk.END)
        self.notes.insert(0, payment["notes"] or "")

        self.editing_payment_id = pid
        self.pay_form.config(text=f"  ✏️  Editing Payment #{pid}  ")
        self.btn_save.config(text="💾  Save Changes", bg=ACCENT)
        self._update_balance_for_selected()

    def _delete_payment(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("No Selection",
                                   "Select a payment row first (single-click)")
            return
        try:
            pid = int(sel[0])
        except (ValueError, IndexError):
            return
        payment = self.api.get_payment(pid)
        if not payment:
            messagebox.showerror("Error", "Payment not found")
            return

        confirm = messagebox.askyesno(
            "Confirm Delete",
            f"Delete this payment?\n\n"
            f"  Date: {payment['date']}\n"
            f"  Amount: Rs. {payment['amount']:,.2f}\n"
            f"  Method: {payment.get('payment_method') or 'Cash'}\n\n"
            f"Customer ka balance wapas purani value pe chala jayega.")
        if not confirm:
            return

        try:
            self.api.delete_payment(pid)
            messagebox.showinfo("Deleted", "Payment deleted!")
            if self.editing_payment_id == pid:
                self._clear_form()
            self._load_payments()
            self._update_balance_for_selected()
            self.on_change()
        except Exception as e:
            messagebox.showerror("Error", str(e))