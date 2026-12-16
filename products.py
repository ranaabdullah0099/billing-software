# products.py
import tkinter as tk
from tkinter import ttk, messagebox

# Theme colors (same as main)
PRIMARY = "#2c3e50"
ACCENT  = "#3498db"
SUCCESS = "#27ae60"
DANGER  = "#e74c3c"
WARN    = "#e67e22"
BG      = "#f5f6fa"


class ProductsTab:
    """Products management tab."""

    def __init__(self, parent, api, on_change=None):
        self.parent = parent
        self.api = api
        self.on_change = on_change or (lambda: None)
        self.frame = parent
        self.editing_product_id = None
        self._build()
        self.refresh()

    # ==================================================
    # UI
    # ==================================================
    def _build(self):
        f = self.frame

        # ---------- FORM ----------
        self.prod_form = tk.LabelFrame(f, text="  Add New Product  ",
                                       font=("Segoe UI", 11, "bold"),
                                       padx=15, pady=12, bg=BG, fg=PRIMARY)
        self.prod_form.pack(fill=tk.X, padx=15, pady=(10, 5))

        form = self.prod_form

        tk.Label(form, text="Product Name *", bg=BG, font=("Segoe UI", 10)).grid(
            row=0, column=0, sticky="w", pady=4)
        self.p_name = tk.Entry(form, width=32, font=("Segoe UI", 10),
                               relief=tk.SOLID, bd=1)
        self.p_name.grid(row=0, column=1, padx=(5, 20), pady=4, ipady=3)

        tk.Label(form, text="Price *", bg=BG, font=("Segoe UI", 10)).grid(
            row=0, column=2, sticky="w", pady=4)
        self.p_rate = tk.Entry(form, width=18, font=("Segoe UI", 10),
                               relief=tk.SOLID, bd=1)
        self.p_rate.grid(row=0, column=3, padx=(5, 20), pady=4, ipady=3)

        tk.Label(form, text="Unit", bg=BG, font=("Segoe UI", 10)).grid(
            row=0, column=4, sticky="w", pady=4)
        self.p_unit = ttk.Combobox(form,
                                   values=["pcs", "copy", "kg", "litre", "box", "meter", "pack"],
                                   width=15, state="readonly", font=("Segoe UI", 10))
        self.p_unit.set("pcs")
        self.p_unit.grid(row=0, column=5, padx=(5, 0), pady=4)

        # Form buttons: Save | Mark Active | Mark Inactive | Clear
        btn_frame = tk.Frame(form, bg=BG)
        btn_frame.grid(row=1, column=0, columnspan=6, pady=(12, 0), sticky="w")

        self.btn_save = tk.Button(btn_frame, text="➕  Add Product", bg=SUCCESS, fg="white",
                                  font=("Segoe UI", 10, "bold"), relief=tk.FLAT,
                                  padx=18, pady=6, cursor="hand2",
                                  command=self._save_product)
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
                  cursor="hand2", command=self._clear_form).pack(side=tk.LEFT)

        # ---------- TOOLBAR ----------
        toolbar = tk.Frame(f, bg=BG)
        toolbar.pack(fill=tk.X, padx=15, pady=(10, 0))

        tk.Label(toolbar, text="🔍 Search:", bg=BG, font=("Segoe UI", 10)).pack(side=tk.LEFT)
        self.search = tk.Entry(toolbar, width=30, font=("Segoe UI", 10),
                               relief=tk.SOLID, bd=1)
        self.search.pack(side=tk.LEFT, padx=5, ipady=2)
        self.search.bind("<KeyRelease>", lambda e: self._load_products())

        self.show_inactive_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(toolbar, text="Show Inactive Products",
                        variable=self.show_inactive_var,
                        command=self._load_products).pack(side=tk.LEFT, padx=15)

        # ---------- TABLE ----------
        tree_frame = tk.Frame(f, bg=BG)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=10)

        cols = ("ID", "Product Name", "Price", "Unit", "Status")
        self.tree = ttk.Treeview(tree_frame, columns=cols, show="headings", height=16)
        widths = {"ID": 60, "Product Name": 320, "Price": 160, "Unit": 140, "Status": 130}
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=widths[c],
                             anchor="center" if c in ("ID", "Price", "Unit", "Status") else "w")

        self.tree.tag_configure("inactive", foreground="#95a5a6")

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<Double-1>", self._on_double_click)

        # ---------- ACTION BAR ----------
        action_bar = tk.Frame(f, bg=BG)
        action_bar.pack(fill=tk.X, padx=15, pady=(0, 10))

        tk.Button(action_bar, text="🗑️  Delete Selected", bg=DANGER, fg="white",
                  font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=14, pady=5,
                  cursor="hand2", command=self._delete_product).pack(side=tk.LEFT, padx=3)

        tk.Label(action_bar,
                 text="(Double-click a row to load it into the form for editing. "
                      "Single-click a row, then use Mark Active/Inactive buttons above.)",
                 bg=BG, fg="#7f8c8d", font=("Segoe UI", 9)).pack(side=tk.LEFT, padx=10)

    # ==================================================
    # DATA LOADING
    # ==================================================
    def refresh(self):
        self._load_products()

    def _load_products(self):
        for r in self.tree.get_children():
            self.tree.delete(r)
        include_inactive = self.show_inactive_var.get()
        search = self.search.get().strip()
        products = self.api.get_products(include_inactive=include_inactive, search=search)
        for p in products:
            status = (p.get("status") or "active").capitalize()
            tags = ("inactive",) if (p.get("status") == "inactive") else ()
            self.tree.insert(
                "", tk.END,
                iid=str(p["id"]),
                values=(
                    p["id"], p["name"],
                    f"Rs. {p['rate']:,.2f}",
                    p.get("unit") or "pcs",
                    status
                ),
                tags=tags
            )

    # ==================================================
    # FORM ACTIONS
    # ==================================================
    def _save_product(self):
        try:
            rate = float(self.p_rate.get())
        except ValueError:
            messagebox.showwarning("Invalid Price", "Please enter a valid price")
            return

        try:
            if self.editing_product_id is None:
                # ADD mode
                self.api.add_product(self.p_name.get(), rate, self.p_unit.get())
                messagebox.showinfo("Success", "Product added successfully!")
            else:
                # UPDATE mode
                self.api.update_product(
                    self.editing_product_id,
                    name=self.p_name.get(),
                    rate=rate,
                    unit=self.p_unit.get()
                )
                messagebox.showinfo("Updated", "Product updated successfully!")

            self._clear_form()
            self._load_products()
            self.on_change()
        except ValueError as e:
            messagebox.showwarning("Not Saved", str(e))
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _clear_form(self):
        self.p_name.delete(0, tk.END)
        self.p_rate.delete(0, tk.END)
        self.p_unit.set("pcs")
        self.editing_product_id = None
        self.prod_form.config(text="  Add New Product  ")
        self.btn_save.config(text="➕  Add Product", bg=SUCCESS)

    def _on_double_click(self, event):
        sel = self.tree.selection()
        if not sel:
            return
        try:
            pid = int(sel[0])
        except (ValueError, IndexError):
            return
        product = self.api.get_product(pid)
        if not product:
            return

        self.p_name.delete(0, tk.END)
        self.p_name.insert(0, product["name"] or "")
        self.p_rate.delete(0, tk.END)
        self.p_rate.insert(0, str(product["rate"] or 0))
        self.p_unit.set(product.get("unit") or "pcs")

        self.editing_product_id = pid
        self.prod_form.config(text=f"  ✏️  Editing: {product['name']}  ")
        self.btn_save.config(text="💾  Save Changes", bg=ACCENT)

    def _set_selected_status(self, new_status):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("No Selection", "Select a product row first")
            return
        try:
            pid = int(sel[0])
        except (ValueError, IndexError):
            messagebox.showerror("Error", "Invalid selection")
            return
        try:
            self.api.set_product_status(pid, new_status)
            messagebox.showinfo("Status Updated",
                                f"Product marked as {new_status.upper()}")
            self._load_products()
            self.on_change()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _delete_product(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("No Selection", "Select a product row first")
            return
        try:
            pid = int(sel[0])
        except (ValueError, IndexError):
            return
        product = self.api.get_product(pid)
        if not product:
            messagebox.showerror("Error", "Product not found")
            return

        confirm = messagebox.askyesno(
            "Confirm Delete",
            f"Delete product:\n\n  {product['name']}\n  Rs. {product['rate']:,.2f}\n\n"
            f"This action cannot be undone. Continue?"
        )
        if not confirm:
            return

        try:
            self.api.delete_product(pid)
            messagebox.showinfo("Deleted", "Product deleted successfully!")
            if self.editing_product_id == pid:
                self._clear_form()
            self._load_products()
            self.on_change()
        except Exception as e:
            messagebox.showerror("Cannot Delete", str(e))