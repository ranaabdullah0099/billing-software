# invoices.py
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
from io import BytesIO
from pathlib import Path
import os
import subprocess
import sys
import time

PRIMARY = "#2c3e50"
ACCENT  = "#3498db"
SUCCESS = "#27ae60"
DANGER  = "#e74c3c"
WARN    = "#e67e22"
BG      = "#f5f6fa"

try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (Table, TableStyle, Paragraph, Spacer,
                                    BaseDocTemplate, PageTemplate, Frame)
    from reportlab.lib.utils import ImageReader
    from reportlab.lib.enums import TA_RIGHT, TA_CENTER, TA_LEFT
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

try:
    import pyperclip
    import pyautogui
    AUTOMATION_AVAILABLE = True
except ImportError:
    AUTOMATION_AVAILABLE = False


class InvoicesTab:
    """Invoice generation + draft/final + Letterhead PDF + WhatsApp share."""

    LETTERHEAD_FOLDER = "letterhead"
    PDF_OUTPUT_FOLDER = "invoices_pdf"

    def __init__(self, parent, api, on_change=None):
        self.parent = parent
        self.api = api
        self.on_change = on_change or (lambda: None)
        self.frame = parent

        self.items = []
        self.editing_invoice_id = None

        self._build()
        self.refresh()

    # ==================================================
    # UI BUILD
    # ==================================================
    def _build(self):
        f = self.frame

        # ---------- TOP BAR ----------
        top_bar = tk.LabelFrame(f, text="  Invoice Details  ",
                                font=("Segoe UI", 10, "bold"),
                                padx=10, pady=6, bg=BG, fg=PRIMARY)
        top_bar.pack(fill=tk.X, padx=10, pady=(6, 3))

        tk.Label(top_bar, text="Invoice #:", bg=BG,
                 font=("Segoe UI", 9)).grid(row=0, column=0, sticky="w")
        self.inv_no_var = tk.StringVar()
        tk.Entry(top_bar, textvariable=self.inv_no_var, width=22,
                 font=("Segoe UI", 9), state="readonly",
                 relief=tk.SOLID, bd=1).grid(row=0, column=1, padx=(3, 15), ipady=2)

        tk.Label(top_bar, text="Date:", bg=BG,
                 font=("Segoe UI", 9)).grid(row=0, column=2, sticky="w")
        self.date_entry = tk.Entry(top_bar, width=13,
                                   font=("Segoe UI", 9), relief=tk.SOLID, bd=1)
        self.date_entry.insert(0, datetime.now().strftime("%d-%m-%Y"))
        self.date_entry.grid(row=0, column=3, padx=(3, 15), ipady=2)

        tk.Label(top_bar, text="Bill To *:", bg=BG,
                 font=("Segoe UI", 9)).grid(row=0, column=4, sticky="w")
        self.customer_combo = ttk.Combobox(top_bar, width=32,
                                           state="readonly", font=("Segoe UI", 9))
        self.customer_combo.grid(row=0, column=5, padx=(3, 0))

        # ---------- PRODUCT ADD BAR ----------
        p_bar = tk.LabelFrame(f, text="  Add Product  ",
                              font=("Segoe UI", 10, "bold"),
                              padx=10, pady=6, bg=BG, fg=PRIMARY)
        p_bar.pack(fill=tk.X, padx=10, pady=3)

        tk.Label(p_bar, text="Product:", bg=BG,
                 font=("Segoe UI", 9)).grid(row=0, column=0)
        self.product_combo = ttk.Combobox(p_bar, width=28, state="readonly",
                                          font=("Segoe UI", 9))
        self.product_combo.grid(row=0, column=1, padx=(3, 10))
        self.product_combo.bind("<<ComboboxSelected>>", self._product_selected)

        tk.Label(p_bar, text="Rate:", bg=BG,
                 font=("Segoe UI", 9)).grid(row=0, column=2)
        self.rate_entry = tk.Entry(p_bar, width=10,
                                   font=("Segoe UI", 9), relief=tk.SOLID, bd=1)
        self.rate_entry.grid(row=0, column=3, padx=(3, 10), ipady=2)

        tk.Label(p_bar, text="Qty:", bg=BG,
                 font=("Segoe UI", 9)).grid(row=0, column=4)
        self.qty_entry = tk.Entry(p_bar, width=8,
                                  font=("Segoe UI", 9), relief=tk.SOLID, bd=1)
        self.qty_entry.grid(row=0, column=5, padx=(3, 10), ipady=2)

        tk.Button(p_bar, text="➕ Add Item", bg=ACCENT, fg="white",
                  font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=12, pady=4,
                  cursor="hand2", command=self._add_item).grid(row=0, column=6, padx=3)

        tk.Button(p_bar, text="🗑 Remove", bg=DANGER, fg="white",
                  font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=8, pady=4,
                  cursor="hand2", command=self._remove_item).grid(row=0, column=7, padx=3)

        # ---------- ITEMS TABLE ----------
        tree_frame = tk.Frame(f, bg=BG)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=3)

        cols = ("Sr", "Product", "Qty", "Rate", "Total")
        self.items_tree = ttk.Treeview(tree_frame, columns=cols, show="headings",
                                       height=5)
        widths = {"Sr": 50, "Product": 380, "Qty": 100, "Rate": 120, "Total": 140}
        for c in cols:
            self.items_tree.heading(c, text=c)
            self.items_tree.column(c, width=widths[c],
                                   anchor="center" if c != "Product" else "w")

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.items_tree.yview)
        self.items_tree.configure(yscrollcommand=vsb.set)
        self.items_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        # ---------- TOTALS + DISCOUNT ----------
        totals_frame = tk.Frame(f, bg=BG)
        totals_frame.pack(fill=tk.X, padx=10, pady=3)

        disc_box = tk.LabelFrame(totals_frame, text="  Discount  ",
                                 font=("Segoe UI", 9, "bold"),
                                 padx=10, pady=6, bg=BG, fg=PRIMARY)
        disc_box.pack(side=tk.LEFT, padx=(0, 15))

        tk.Label(disc_box, text="Discount: Rs.",
                 bg=BG, font=("Segoe UI", 9)).pack(side=tk.LEFT)
        self.discount_entry = tk.Entry(disc_box, width=10,
                                       font=("Segoe UI", 9), relief=tk.SOLID, bd=1)
        self.discount_entry.insert(0, "0")
        self.discount_entry.pack(side=tk.LEFT, padx=3, ipady=2)
        self.discount_entry.bind("<KeyRelease>", lambda e: self._update_totals())

        tot_box = tk.Frame(totals_frame, bg=BG)
        tot_box.pack(side=tk.RIGHT)

        self.subtotal_label = tk.Label(tot_box, text="Subtotal: Rs. 0.00",
                                       bg=BG, font=("Segoe UI", 9))
        self.subtotal_label.pack(anchor="e")

        self.discount_label = tk.Label(tot_box, text="Discount: Rs. 0.00",
                                       bg=BG, font=("Segoe UI", 9))
        self.discount_label.pack(anchor="e")

        self.grand_label = tk.Label(tot_box, text="Grand Total: Rs. 0.00",
                                    bg=BG, font=("Segoe UI", 12, "bold"),
                                    fg=PRIMARY)
        self.grand_label.pack(anchor="e", pady=(3, 0))

        # ---------- ACTION BUTTONS ----------
        action_frame = tk.Frame(f, bg=BG)
        action_frame.pack(fill=tk.X, padx=10, pady=3)

        self.btn_save = tk.Button(action_frame, text="💾  Save as Draft",
                                  bg=SUCCESS, fg="white",
                                  font=("Segoe UI", 9, "bold"), relief=tk.FLAT,
                                  padx=14, pady=5, cursor="hand2",
                                  command=self._save_invoice)
        self.btn_save.pack(side=tk.LEFT, padx=(0, 6))

        self.btn_finalize = tk.Button(action_frame, text="✅  Finalize Invoice",
                                      bg="#16a085", fg="white",
                                      font=("Segoe UI", 9, "bold"), relief=tk.FLAT,
                                      padx=14, pady=5, cursor="hand2",
                                      command=self._finalize_invoice)
        self.btn_finalize.pack(side=tk.LEFT, padx=(0, 6))

        tk.Button(action_frame, text="📄  Generate PDF",
                  bg="#8e44ad", fg="white",
                  font=("Segoe UI", 9, "bold"), relief=tk.FLAT,
                  padx=14, pady=5, cursor="hand2",
                  command=self._generate_pdf).pack(side=tk.LEFT, padx=(0, 6))

        tk.Button(action_frame, text="🟢  WhatsApp",
                  bg="#25D366", fg="white",
                  font=("Segoe UI", 9, "bold"), relief=tk.FLAT,
                  padx=14, pady=5, cursor="hand2",
                  command=self._whatsapp_share_invoice).pack(side=tk.LEFT, padx=(0, 6))

        tk.Button(action_frame, text="🧹  New / Clear",
                  bg="#95a5a6", fg="white",
                  font=("Segoe UI", 9, "bold"), relief=tk.FLAT,
                  padx=14, pady=5, cursor="hand2",
                  command=self._clear_form).pack(side=tk.LEFT, padx=(0, 6))

        # ---------- DRAFT INVOICES TABLE ----------
        draft_frame = tk.LabelFrame(f, text="  Saved Invoices  ",
                                    font=("Segoe UI", 10, "bold"),
                                    padx=8, pady=4, bg=BG, fg=PRIMARY)
        draft_frame.pack(fill=tk.X, padx=10, pady=(3, 8))

        draft_header = tk.Frame(draft_frame, bg=BG)
        draft_header.pack(fill=tk.X, pady=(0, 4))

        tk.Label(draft_header,
                 text="Select an invoice → Generate PDF / WhatsApp  •  Double-click EDIT  •  Right-click for more",
                 bg=BG, fg="#7f8c8d", font=("Segoe UI", 8)).pack(side=tk.LEFT)

        tk.Button(draft_header, text="🔄  Refresh",
                  bg=ACCENT, fg="white",
                  font=("Segoe UI", 8, "bold"), relief=tk.FLAT,
                  padx=10, pady=3, cursor="hand2",
                  command=self.refresh).pack(side=tk.RIGHT, padx=2)

        draft_tree_frame = tk.Frame(draft_frame, bg=BG)
        draft_tree_frame.pack(fill=tk.X)

        cols2 = ("ID", "Invoice #", "Date", "Customer", "Total", "Status")
        self.draft_tree = ttk.Treeview(draft_tree_frame, columns=cols2,
                                       show="headings", height=4)
        w2 = {"ID": 40, "Invoice #": 150, "Date": 95, "Customer": 230,
              "Total": 110, "Status": 90}
        for c in cols2:
            self.draft_tree.heading(c, text=c)
            self.draft_tree.column(c, width=w2[c],
                                   anchor="center" if c != "Customer" else "w")

        self.draft_tree.tag_configure("final", foreground="#16a085")

        vsb2 = ttk.Scrollbar(draft_tree_frame, orient="vertical",
                             command=self.draft_tree.yview)
        self.draft_tree.configure(yscrollcommand=vsb2.set)
        self.draft_tree.pack(side=tk.LEFT, fill=tk.X, expand=True)
        vsb2.pack(side=tk.RIGHT, fill=tk.Y)

        self.draft_tree.bind("<Double-1>", self._load_draft_for_edit)
        self.draft_tree.bind("<Button-3>", self._show_context_menu)

        self.context_menu = tk.Menu(self.frame, tearoff=0)
        self.context_menu.add_command(label="✏️  Edit (auto-reopen if final)",
                                      command=self._edit_selected_draft)
        self.context_menu.add_command(label="📄  Generate PDF",
                                      command=self._pdf_selected_draft)
        self.context_menu.add_command(label="🟢  Send on WhatsApp",
                                      command=self._whatsapp_selected_draft)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="🗑️  Delete",
                                      command=self._delete_selected_draft)

    # ==================================================
    # REFRESH / LOAD
    # ==================================================
    def refresh(self):
        self._load_customers()
        self._load_products()
        self._load_drafts()
        if not self.inv_no_var.get():
            self._new_invoice_number()

    def _new_invoice_number(self):
        self.inv_no_var.set(self.api.generate_invoice_no())

    def _load_customers(self):
        customers = self.api.get_customers(include_inactive=False)
        self.customer_combo["values"] = [
            f"{c['id']} - {c['company_name']}" for c in customers
        ]

    def _load_products(self):
        products = self.api.get_products(include_inactive=False)
        self.product_combo["values"] = [
            f"{p['id']} - {p['name']}" for p in products
        ]

    def _load_drafts(self):
        for r in self.draft_tree.get_children():
            self.draft_tree.delete(r)
        for inv in self.api.get_invoices():
            status = inv.get("status", "draft")
            tags = ("final",) if status == "final" else ()
            self.draft_tree.insert(
                "", tk.END, iid=str(inv["id"]),
                values=(
                    inv["id"], inv["invoice_no"], inv["date"],
                    inv["customer_name"] or "-",
                    f"Rs. {inv['total_amount']:,.2f}",
                    status.capitalize()
                ),
                tags=tags
            )

    # ==================================================
    # HELPER — Selected invoice ID
    # ==================================================
    def _get_selected_invoice_id(self):
        sel = self.draft_tree.selection()
        if not sel:
            return None
        try:
            return int(sel[0])
        except (ValueError, IndexError):
            return None

    # ==================================================
    # ITEM ACTIONS
    # ==================================================
    def _product_selected(self, event):
        sel = self.product_combo.get()
        if not sel:
            return
        try:
            pid = int(sel.split(" - ")[0])
        except (ValueError, IndexError):
            return
        product = self.api.get_product(pid)
        if product:
            self.rate_entry.delete(0, tk.END)
            self.rate_entry.insert(0, str(product["rate"]))

    def _add_item(self):
        sel = self.product_combo.get()
        if not sel:
            messagebox.showwarning("Missing", "Select a product")
            return
        try:
            pid = int(sel.split(" - ")[0])
            pname = " - ".join(sel.split(" - ")[1:])
        except (ValueError, IndexError):
            return
        try:
            rate = float(self.rate_entry.get())
            qty = float(self.qty_entry.get())
        except ValueError:
            messagebox.showwarning("Invalid", "Rate aur Qty sahi numbers hone chahiye")
            return

        if rate <= 0 or qty <= 0:
            messagebox.showwarning("Invalid", "Rate aur Qty > 0 hone chahiye")
            return

        self.items.append({
            "product_id": pid, "product_name": pname,
            "rate": rate, "quantity": qty
        })
        self._refresh_items_table()
        self.qty_entry.delete(0, tk.END)

    def _remove_item(self):
        sel = self.items_tree.selection()
        if not sel:
            return
        idx = self.items_tree.index(sel[0])
        self.items_tree.delete(sel[0])
        self.items.pop(idx)
        self._refresh_items_table()

    def _refresh_items_table(self):
        for r in self.items_tree.get_children():
            self.items_tree.delete(r)
        for i, it in enumerate(self.items, start=1):
            amount = it["rate"] * it["quantity"]
            self.items_tree.insert("", tk.END, values=(
                i, it["product_name"], it["quantity"],
                f"{it['rate']:,.2f}", f"{amount:,.2f}"))
        self._update_totals()

    # ==================================================
    # TOTALS
    # ==================================================
    def _get_totals(self):
        subtotal = sum(i["rate"] * i["quantity"] for i in self.items)
        try:
            discount = float(self.discount_entry.get() or 0)
        except ValueError:
            discount = 0
        if discount < 0:
            discount = 0
        if discount > subtotal:
            discount = subtotal
        grand = subtotal - discount
        return subtotal, discount, grand

    def _update_totals(self):
        sub, disc, grand = self._get_totals()
        self.subtotal_label.config(text=f"Subtotal: Rs. {sub:,.2f}")
        self.discount_label.config(text=f"Discount: Rs. {disc:,.2f}")
        self.grand_label.config(text=f"Grand Total: Rs. {grand:,.2f}")

    # ==================================================
    # SAVE / CLEAR / EDIT
    # ==================================================
    def _save_invoice(self):
        if not self.customer_combo.get():
            messagebox.showwarning("Missing", "Select customer")
            return
        if not self.items:
            messagebox.showwarning("Missing", "Add at least one item")
            return

        try:
            cid = int(self.customer_combo.get().split(" - ")[0])
        except (ValueError, IndexError):
            messagebox.showerror("Error", "Invalid customer selection")
            return

        date = self.date_entry.get().strip() or datetime.now().strftime("%d-%m-%Y")
        sub, disc, grand = self._get_totals()
        inv_no = self.inv_no_var.get().strip()

        try:
            if self.editing_invoice_id is None:
                inv_id, final_no, total = self.api.create_invoice(
                    customer_id=cid, items=self.items,
                    paid_amount=0, notes="", discount=disc,
                    invoice_no=inv_no, date=date)
                messagebox.showinfo("Saved", f"Invoice {final_no} saved as draft!\n"
                                             f"Total: Rs. {total:,.2f}")
            else:
                self.api.update_invoice(
                    self.editing_invoice_id,
                    customer_id=cid, items=self.items,
                    discount=disc, invoice_no=inv_no, date=date)
                messagebox.showinfo("Updated", "Invoice updated successfully!")

            self._clear_form()
            self._load_drafts()
            self.on_change()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _finalize_invoice(self):
        if not self.customer_combo.get() or not self.items:
            messagebox.showwarning("Incomplete",
                                   "Pehle customer + items add karein")
            return

        try:
            cid = int(self.customer_combo.get().split(" - ")[0])
        except (ValueError, IndexError):
            return
        date = self.date_entry.get().strip() or datetime.now().strftime("%d-%m-%Y")
        sub, disc, grand = self._get_totals()
        inv_no = self.inv_no_var.get().strip()

        try:
            if self.editing_invoice_id is None:
                inv_id, final_no, total = self.api.create_invoice(
                    customer_id=cid, items=self.items,
                    paid_amount=0, notes="", discount=disc,
                    invoice_no=inv_no, date=date)
            else:
                self.api.update_invoice(
                    self.editing_invoice_id,
                    customer_id=cid, items=self.items,
                    discount=disc, invoice_no=inv_no, date=date)
                inv_id = self.editing_invoice_id

            self.api.finalize_invoice(inv_id)
            messagebox.showinfo("Finalized",
                                "Invoice finalized successfully!\n"
                                "Now generating PDF...")
            self._clear_form()
            self._load_drafts()
            self.on_change()

            self._build_pdf(inv_id)
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _clear_form(self):
        self.editing_invoice_id = None
        self.items = []
        self._refresh_items_table()
        self.customer_combo.set("")
        self.date_entry.delete(0, tk.END)
        self.date_entry.insert(0, datetime.now().strftime("%d-%m-%Y"))
        self.discount_entry.delete(0, tk.END)
        self.discount_entry.insert(0, "0")
        self._update_totals()
        self._new_invoice_number()
        self.product_combo.set("")
        self.rate_entry.delete(0, tk.END)
        self.qty_entry.delete(0, tk.END)
        self.btn_save.config(text="💾  Save as Draft")

    # ==================================================
    # DRAFT ACTIONS
    # ==================================================
    def _show_context_menu(self, event):
        sel = self.draft_tree.identify_row(event.y)
        if sel:
            self.draft_tree.selection_set(sel)
            self.context_menu.tk_popup(event.x_root, event.y_root)

    def _load_draft_for_edit(self, event):
        sel = self.draft_tree.selection()
        if sel:
            self._edit_selected_draft()

    def _edit_selected_draft(self):
        sel = self.draft_tree.selection()
        if not sel:
            return
        try:
            inv_id = int(sel[0])
        except (ValueError, IndexError):
            return
        invoice = self.api.get_invoice(inv_id)
        if not invoice:
            return

        if invoice.get("status") == "final":
            if not messagebox.askyesno(
                "Reopen Final Invoice?",
                "Yeh invoice FINAL hai.\n\n"
                "Edit karne ke liye isko DRAFT mein convert karna hoga.\n"
                "Continue?"):
                return
            try:
                self.api.set_invoice_status(inv_id, "draft")
            except Exception as e:
                messagebox.showerror("Error", str(e))
                return
            self._load_drafts()

        items = self.api.get_invoice_items(inv_id)

        self.editing_invoice_id = inv_id
        self.inv_no_var.set(invoice["invoice_no"])
        self.date_entry.delete(0, tk.END)
        self.date_entry.insert(0, invoice["date"] or "")

        cstr = f"{invoice['customer_id']} - "
        for v in self.customer_combo["values"]:
            if v.startswith(cstr):
                self.customer_combo.set(v)
                break

        self.items = []
        for it in items:
            self.items.append({
                "product_id": it["product_id"],
                "product_name": it["product_name"],
                "rate": it["rate"],
                "quantity": it["quantity"]
            })
        self._refresh_items_table()

        disc = invoice.get("discount") or 0
        self.discount_entry.delete(0, tk.END)
        self.discount_entry.insert(0, f"{disc:.2f}")
        self._update_totals()

        self.btn_save.config(text="💾  Update Invoice")

    def _delete_selected_draft(self):
        sel = self.draft_tree.selection()
        if not sel:
            return
        try:
            inv_id = int(sel[0])
        except (ValueError, IndexError):
            return
        invoice = self.api.get_invoice(inv_id)
        if invoice and invoice.get("status") == "final":
            confirm = messagebox.askyesno(
                "Delete Final Invoice?",
                "Yeh FINAL invoice hai. Delete karein?\n\n"
                "Customer ka balance wapas update ho jayega.")
        else:
            confirm = messagebox.askyesno(
                "Confirm Delete",
                "Delete this invoice?\n\n"
                "Customer ka balance bhi wapas update ho jayega.")
        if not confirm:
            return
        try:
            self.api.delete_invoice(inv_id)
            messagebox.showinfo("Deleted", "Invoice deleted!")
            if self.editing_invoice_id == inv_id:
                self._clear_form()
            self._load_drafts()
            self.on_change()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    # ==================================================
    # PDF GENERATION
    # ==================================================
    def _pdf_selected_draft(self):
        sel = self.draft_tree.selection()
        if not sel:
            messagebox.showwarning("No Selection",
                                   "Pehle drafts table mein invoice select karein")
            return
        try:
            inv_id = int(sel[0])
        except (ValueError, IndexError):
            return
        self._generate_pdf(invoice_id=inv_id)

    def _generate_pdf(self, invoice_id=None):
        if not REPORTLAB_AVAILABLE:
            messagebox.showerror("Missing Library",
                                 "PDF generate karne ke liye reportlab chahiye:\n\n"
                                 "pip install reportlab")
            return

        if invoice_id is not None:
            self._build_pdf(invoice_id)
            return

        sel_id = self._get_selected_invoice_id()
        if sel_id is not None:
            self._build_pdf(sel_id)
            return

        if not self.customer_combo.get() or not self.items:
            messagebox.showwarning(
                "Nothing to Generate",
                "Drafts table se koi invoice select karein\n"
                "YA form mein customer + items add karein")
            return

        try:
            cid = int(self.customer_combo.get().split(" - ")[0])
        except (ValueError, IndexError):
            return
        date = self.date_entry.get().strip() or datetime.now().strftime("%d-%m-%Y")
        sub, disc, grand = self._get_totals()
        inv_no = self.inv_no_var.get().strip()

        try:
            if self.editing_invoice_id is None:
                inv_id, final_no, total = self.api.create_invoice(
                    customer_id=cid, items=self.items,
                    paid_amount=0, notes="", discount=disc,
                    invoice_no=inv_no, date=date)
            else:
                self.api.update_invoice(
                    self.editing_invoice_id, customer_id=cid,
                    items=self.items, discount=disc,
                    invoice_no=inv_no, date=date)
                inv_id = self.editing_invoice_id
            self._clear_form()
            self._load_drafts()
            self.on_change()
            self._build_pdf(inv_id)
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _find_letterhead(self):
        folder = Path(self.LETTERHEAD_FOLDER)
        if not folder.exists():
            return None
        for ext in ("png", "jpg", "jpeg", "gif", "bmp"):
            for f in folder.glob(f"letterhead*.{ext}"):
                return str(f)
            for f in folder.glob(f"*.{ext}"):
                return str(f)
        return None

    def _build_pdf(self, invoice_id):
        invoice = self.api.get_invoice(invoice_id)
        if not invoice:
            messagebox.showerror("Error", "Invoice not found")
            return
        items = self.api.get_invoice_items(invoice_id)
        customer = self.api.get_customer(invoice["customer_id"])

        lh = self._find_letterhead()
        if not lh:
            messagebox.showwarning(
                "Letterhead Missing",
                f"Letterhead image nahi mili!\n\n"
                f"Path: {Path(self.LETTERHEAD_FOLDER).absolute()}\n\n"
                f"Letterhead folder mein 'letterhead.png' (ya .jpg) rakhein.")
            return

        default_name = f"{invoice['invoice_no']}.pdf"
        fp = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")],
            initialfile=default_name)
        if not fp:
            return

        try:
            self._create_pdf_professional(fp, invoice, items, customer, lh)
            messagebox.showinfo("PDF Generated", f"PDF saved:\n{fp}")
        except Exception as e:
            messagebox.showerror("PDF Error", str(e))

    def _create_pdf_professional(self, filepath, invoice, items, customer, letterhead_path):
        """Professional PDF — modern title, dynamic table, letterhead."""
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import (Table, TableStyle, Paragraph, Spacer,
                                        BaseDocTemplate, PageTemplate, Frame)
        from reportlab.lib.utils import ImageReader
        from reportlab.lib.enums import TA_RIGHT, TA_CENTER, TA_LEFT

        page_w, page_h = A4
        BRAND_BLUE = colors.HexColor("#1F4E9E")
        TEXT_DARK = colors.HexColor("#1a1a1a")
        TEXT_MUTED = colors.HexColor("#7f8c8d")
        GRID_COLOR = colors.HexColor("#B0B7C3")

        side_margin = 12 * mm
        content_top_gap = 38 * mm
        content_bottom_gap = 18 * mm

        top_margin = content_top_gap
        bottom_margin = content_bottom_gap

        content_top = page_h - top_margin
        frame = Frame(
            side_margin, bottom_margin,
            page_w - 2 * side_margin,
            content_top - bottom_margin,
            id="content",
            leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0
        )

        def draw_background(canvas, doc):
            canvas.saveState()
            canvas.drawImage(
                ImageReader(letterhead_path),
                0, 0, width=page_w, height=page_h,
                mask="auto", preserveAspectRatio=False,
            )
            canvas.restoreState()

        doc = BaseDocTemplate(
            filepath, pagesize=A4,
            leftMargin=side_margin, rightMargin=side_margin,
            topMargin=top_margin, bottomMargin=bottom_margin,
            title=f"Billing Invoice {invoice['invoice_no']}",
            author="Billing Software"
        )
        doc.addPageTemplates([
            PageTemplate(id="bg", frames=[frame], onPage=draw_background)
        ])

        story = []
        styles = getSampleStyleSheet()
        col_w = page_w - 2 * side_margin

        style_bar_white = ParagraphStyle(
            "BarW", parent=styles["Normal"],
            fontSize=9.5, fontName="Helvetica-Bold",
            textColor=colors.white, leading=12)
        style_bar_white_c = ParagraphStyle(
            "BarWC", parent=style_bar_white, alignment=TA_CENTER)
        style_bill_company = ParagraphStyle(
            "BillCo", parent=styles["Normal"],
            fontSize=11, fontName="Helvetica-Bold",
            textColor=TEXT_DARK, leading=14)
        style_meta_val = ParagraphStyle(
            "MetaVal", parent=styles["Normal"],
            fontSize=10.5, fontName="Helvetica",
            textColor=TEXT_DARK, alignment=TA_RIGHT, leading=14)
        style_item = ParagraphStyle(
            "ItemC", parent=styles["Normal"],
            fontSize=10, fontName="Helvetica",
            textColor=TEXT_DARK, leading=13)
        style_item_c = ParagraphStyle(
            "ItemCC", parent=style_item, alignment=TA_CENTER)
        style_item_r = ParagraphStyle(
            "ItemCR", parent=style_item, alignment=TA_RIGHT)
        style_note_body = ParagraphStyle(
            "NoteBody", parent=styles["Normal"],
            fontSize=9.5, fontName="Helvetica",
            textColor=TEXT_DARK, leading=13)
        style_tot_lbl = ParagraphStyle(
            "TotLbl", parent=styles["Normal"],
            fontSize=10.5, fontName="Helvetica-Bold",
            textColor=TEXT_DARK, leading=15)
        style_tot_val = ParagraphStyle(
            "TotVal", parent=styles["Normal"],
            fontSize=10.5, fontName="Helvetica",
            textColor=TEXT_DARK, alignment=TA_RIGHT, leading=15)
        style_tot_grand_lbl = ParagraphStyle(
            "TotGrandLbl", parent=styles["Normal"],
            fontSize=11.5, fontName="Helvetica-Bold",
            textColor=TEXT_DARK, leading=16)
        style_tot_grand_val = ParagraphStyle(
            "TotGrandVal", parent=styles["Normal"],
            fontSize=11.5, fontName="Helvetica-Bold",
            textColor=TEXT_DARK, alignment=TA_RIGHT, leading=16)

        # ---- Modern title ----
        story.append(Paragraph(
            '<font color="#7f8c8d"><b>I N V O I C E</b></font>',
            ParagraphStyle("InvLabel", parent=styles["Normal"],
                           fontSize=9, fontName="Helvetica-Bold",
                           textColor=TEXT_MUTED,
                           alignment=TA_CENTER, leading=12)))
        story.append(Spacer(1, 1 * mm))
        story.append(Paragraph(
            '<b>BILLING INVOICE</b>',
            ParagraphStyle("InvTitle", parent=styles["Normal"],
                           fontSize=20, fontName="Helvetica-Bold",
                           textColor=BRAND_BLUE,
                           alignment=TA_CENTER, leading=24)))
        story.append(Spacer(1, 2.5 * mm))

        accent_line = Table([[""]], colWidths=[col_w * 0.30], rowHeights=[2])
        accent_line.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), BRAND_BLUE)]))
        accent_wrap = Table([["", accent_line, ""]],
                            colWidths=[col_w * 0.35, col_w * 0.30, col_w * 0.35])
        accent_wrap.setStyle(TableStyle([
            ("ALIGN", (1, 0), (1, 0), "CENTER"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        story.append(accent_wrap)
        story.append(Spacer(1, 4 * mm))

        # ---- Bill To + Invoice No + Date ----
        billto_bar = Table(
            [[Paragraph("BILL TO:", style_bar_white)]],
            colWidths=[col_w * 0.50])
        billto_bar.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BRAND_BLUE),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))

        right_bar = Table(
            [[Paragraph("INVOICE NO.", style_bar_white_c),
              Paragraph("DATE", style_bar_white_c)]],
            colWidths=[col_w * 0.25, col_w * 0.25])
        right_bar.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BRAND_BLUE),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))

        bars_row = Table([[billto_bar, right_bar]],
                         colWidths=[col_w * 0.50, col_w * 0.50])
        bars_row.setStyle(TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(bars_row)
        story.append(Spacer(1, 2 * mm))

        company_name_upper = (customer["company_name"] or "").upper()
        left_vals = Table(
            [[Paragraph(f'<b>{company_name_upper}</b>', style_bill_company)]],
            colWidths=[col_w * 0.50])
        left_vals.setStyle(TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]))

        right_vals = Table(
            [[Paragraph(f'{invoice["invoice_no"]}', style_meta_val),
              Paragraph(f'{invoice["date"]}', style_meta_val)]],
            colWidths=[col_w * 0.25, col_w * 0.25])
        right_vals.setStyle(TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))

        vals_row = Table([[left_vals, right_vals]],
                         colWidths=[col_w * 0.50, col_w * 0.50])
        vals_row.setStyle(TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(vals_row)
        story.append(Spacer(1, 5 * mm))

        # ---- Items table (dynamic) ----
        header_cells = [
            Paragraph("Sr No", style_bar_white_c),
            Paragraph("Item Description", style_bar_white),
            Paragraph("Quantity", style_bar_white_c),
            Paragraph("Price", style_bar_white_c),
            Paragraph("Total", style_bar_white_c),
        ]

        data = [header_cells]
        subtotal = 0
        for idx, it in enumerate(items, start=1):
            amount = it["rate"] * it["quantity"]
            subtotal += amount
            data.append([
                Paragraph(str(idx), style_item_c),
                Paragraph(it["product_name"], style_item),
                Paragraph(f'{it["quantity"]:g}', style_item_c),
                Paragraph(f'{it["rate"]:,.2f}', style_item_r),
                Paragraph(f'{amount:,.2f}', style_item_r),
            ])

        col_widths = [
            col_w * 0.07,
            col_w * 0.49,
            col_w * 0.11,
            col_w * 0.16,
            col_w * 0.17,
        ]
        row_heights = [9 * mm] + [8 * mm] * len(items)

        item_table = Table(
            data,
            colWidths=col_widths,
            rowHeights=row_heights,
            repeatRows=1,
        )
        item_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), BRAND_BLUE),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("GRID", (0, 0), (-1, -1), 0.5, GRID_COLOR),
            ("BOX", (0, 0), (-1, -1), 0.8, BRAND_BLUE),
        ]))
        story.append(item_table)
        story.append(Spacer(1, 8 * mm))

        # ---- Bottom: Note + Totals ----
        discount = subtotal - (invoice.get("total_amount") or 0)
        if discount < 0:
            discount = 0
        grand = invoice.get("total_amount") or subtotal

        note_text = (
            '<b>Note:</b><br/>'
            'Please Make Payment to JazCash<br/>'
            'Acc # 03026422655 Rana Abdullah'
        )
        note_para = Paragraph(note_text, style_note_body)

        tot_data = [
            [Paragraph("Subtotal", style_tot_lbl),
             Paragraph(f"{subtotal:,.2f}", style_tot_val)],
            [Paragraph("Discount", style_tot_lbl),
             Paragraph(f"-{discount:,.2f}", style_tot_val)],
            [Paragraph("Total", style_tot_grand_lbl),
             Paragraph(f"Rs {grand:,.2f}", style_tot_grand_val)],
        ]
        tot_table = Table(tot_data, colWidths=[col_w * 0.20, col_w * 0.20])
        tot_table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LINEABOVE", (0, 2), (-1, 2), 1, TEXT_DARK),
        ]))

        bottom_row = Table(
            [[note_para, tot_table]],
            colWidths=[col_w * 0.60, col_w * 0.40])
        bottom_row.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ("ALIGN", (1, 0), (1, 0), "RIGHT"),
        ]))
        story.append(bottom_row)
        story.append(Spacer(1, 8 * mm))

        # ---- Disclaimer ----
        disclaimer = Paragraph(
            '<i>This is a computer-generated invoice slip and does not '
            'require a physical signature.</i>',
            ParagraphStyle("Disclaimer", parent=styles["Normal"],
                           fontSize=8.5, fontName="Helvetica-Oblique",
                           textColor=TEXT_MUTED,
                           alignment=TA_CENTER, leading=11))
        story.append(disclaimer)

        doc.build(story)

    # ==================================================
    # WHATSAPP SHARE — INVOICE
    # ==================================================
    def _whatsapp_selected_draft(self):
        sel = self.draft_tree.selection()
        if not sel:
            messagebox.showwarning("No Selection",
                                   "Pehle drafts table mein invoice select karein")
            return
        try:
            inv_id = int(sel[0])
        except (ValueError, IndexError):
            return
        self._whatsapp_send_invoice(invoice_id=inv_id)

    def _whatsapp_share_invoice(self):
        if not REPORTLAB_AVAILABLE:
            messagebox.showerror("Missing Library",
                                 "PDF ke liye reportlab chahiye:\n\npip install reportlab")
            return

        sel_id = self._get_selected_invoice_id()
        if sel_id is not None:
            self._whatsapp_send_invoice(invoice_id=sel_id)
            return

        if self.editing_invoice_id is not None:
            self._whatsapp_send_invoice(invoice_id=self.editing_invoice_id)
            return

        if not self.customer_combo.get() or not self.items:
            messagebox.showwarning(
                "Nothing to Send",
                "Drafts table se koi invoice select karein\n"
                "YA form mein customer + items add karein")
            return

        try:
            cid = int(self.customer_combo.get().split(" - ")[0])
        except (ValueError, IndexError):
            return
        date = self.date_entry.get().strip() or datetime.now().strftime("%d-%m-%Y")
        sub, disc, grand = self._get_totals()
        inv_no = self.inv_no_var.get().strip()

        try:
            inv_id, final_no, total = self.api.create_invoice(
                customer_id=cid, items=self.items,
                paid_amount=0, notes="", discount=disc,
                invoice_no=inv_no, date=date)
            self._clear_form()
            self._load_drafts()
            self.on_change()
            self._whatsapp_send_invoice(invoice_id=inv_id)
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _whatsapp_send_invoice(self, invoice_id):
        """Auto-save PDF + verify + WhatsApp Desktop send."""
        if not REPORTLAB_AVAILABLE:
            messagebox.showerror("Missing Library",
                                 "PDF ke liye reportlab chahiye:\n\npip install reportlab")
            return

        invoice = self.api.get_invoice(invoice_id)
        if not invoice:
            messagebox.showerror("Error", "Invoice not found")
            return
        items = self.api.get_invoice_items(invoice_id)
        customer = self.api.get_customer(invoice["customer_id"])
        if not customer:
            messagebox.showerror("Error", "Customer not found")
            return

        lh = self._find_letterhead()
        if not lh:
            messagebox.showwarning(
                "Letterhead Missing",
                f"Letterhead image nahi mili!\n\n"
                f"Path: {Path(self.LETTERHEAD_FOLDER).absolute()}\n\n"
                f"Letterhead folder mein 'letterhead.png' (ya .jpg) rakhein.")
            return

        # ---- Auto-save PDF ----
        out_dir = Path(self.PDF_OUTPUT_FOLDER).resolve()
        out_dir.mkdir(exist_ok=True)
        safe_name = "".join(ch for ch in invoice["invoice_no"]
                            if ch.isalnum() or ch in "_-").strip() or "invoice"
        fp = str((out_dir / f"{safe_name}.pdf").resolve())

        try:
            self._create_pdf_professional(fp, invoice, items, customer, lh)
        except Exception as e:
            messagebox.showerror("PDF Error", str(e))
            return

        # ---- Verify PDF exists & has content ----
        if not os.path.exists(fp):
            messagebox.showerror("PDF Error", f"PDF file nahi bani:\n{fp}")
            return
        file_size = os.path.getsize(fp)
        if file_size < 500:
            messagebox.showerror(
                "PDF Empty",
                f"PDF file khali hai ({file_size} bytes).\n"
                f"Letterhead ya items check karein.\n\n"
                f"Path: {fp}")
            return

        # ---- Phone check ----
        if not AUTOMATION_AVAILABLE:
            messagebox.showwarning(
                "Missing Library",
                "WhatsApp automation ke liye:\n\n"
                "pip install pyperclip pyautogui\n\n"
                f"PDF saved at: {fp}")
            return

        phone = (customer.get("phone") or "").strip()
        if not phone:
            messagebox.showwarning(
                "No Phone",
                "Customer ka phone number nahi hai.\n"
                "Customers tab se add karein.\n\n"
                f"PDF save ho gayi: {fp}")
            return

        digits = "".join(ch for ch in phone if ch.isdigit())
        if digits.startswith("0") and len(digits) == 11:
            digits = "92" + digits[1:]
        elif digits.startswith("3") and len(digits) == 10:
            digits = "92" + digits

        # ---- Confirmation ----
        if not messagebox.askyesno(
            "Send on WhatsApp",
            f"WhatsApp Desktop pe invoice bhejein:\n\n"
            f"Invoice: {invoice['invoice_no']}\n"
            f"Customer: {customer['company_name']}\n"
            f"Phone: +{digits}\n"
            f"Total: Rs. {invoice['total_amount']:,.2f}\n"
            f"PDF: {Path(fp).name}  ({file_size:,} bytes)\n\n"
            f"⚠ 2-3 seconds wait karein — koi key na dabayein.\n\n"
            f"Continue?"):
            return

        # ---- WhatsApp Desktop automation ----
        try:
            pyperclip.copy(digits)

            whatsapp_paths = [
                os.path.expandvars(r"%LOCALAPPDATA%\Programs\WhatsApp\WhatsApp.exe"),
                os.path.expandvars(r"%LOCALAPPDATA%\WhatsApp\WhatsApp.exe"),
                r"C:\Program Files\WhatsApp\WhatsApp.exe",
                r"C:\Program Files (x86)\WhatsApp\WhatsApp.exe",
            ]
            launched = False
            for wp in whatsapp_paths:
                if os.path.exists(wp):
                    os.startfile(wp)
                    launched = True
                    break
            if not launched:
                try:
                    os.startfile("whatsapp:")
                except Exception:
                    subprocess.Popen(["start", "whatsapp:"], shell=True)

            time.sleep(3)
            pyautogui.hotkey("ctrl", "n")
            time.sleep(1.5)
            pyautogui.hotkey("ctrl", "v")
            time.sleep(1.5)
            pyautogui.press("enter")
            time.sleep(2)

            # ---- Copy PDF file to clipboard (robust method) ----
            fp_win = str(Path(fp).resolve())
            ps_script = (
                'Add-Type -AssemblyName System.Windows.Forms; '
                '$files = New-Object System.Collections.Specialized.StringCollection; '
                f'$files.Add("{fp_win}"); '
                '[System.Windows.Forms.Clipboard]::SetFileDropList($files)'
            )
            subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_script],
                capture_output=True, text=True, timeout=10)
            time.sleep(0.7)

            pyautogui.hotkey("ctrl", "v")
            time.sleep(2.5)
            pyautogui.press("enter")
            time.sleep(1)

            messagebox.showinfo(
                "WhatsApp Send Triggered",
                f"Invoice {invoice['invoice_no']}\n"
                f"Sent to: +{digits}\n\n"
                f"PDF: {Path(fp).name}\n"
                f"Size: {file_size:,} bytes\n\n"
                f"⚠ Agar WhatsApp mein document attach nahi hua,\n"
                f"to manually check karein ya paperclip icon use karein:\n"
                f"PDF location: {fp}")

        except Exception as e:
            messagebox.showerror(
                "WhatsApp Error",
                f"Automation mein error:\n{e}\n\n"
                f"Manual method:\n"
                f"1. WhatsApp Desktop kholein\n"
                f"2. Phone: +{digits}\n"
                f"3. PDF attach karein: {fp}")