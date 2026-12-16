# company_ledger.py
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
from pathlib import Path
import os
import subprocess
import time

PRIMARY = "#2c3e50"
ACCENT  = "#3498db"
SUCCESS = "#27ae60"
DANGER  = "#e74c3c"
WARN    = "#e67e22"
BG      = "#f5f6fa"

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


class CompanyLedgerTab:
    """Company-wise transactions (Invoices + Payments) + Statement PDF."""

    LETTERHEAD_FOLDER = "letterhead"

    def __init__(self, parent, api, on_change=None):
        self.parent = parent
        self.api = api
        self.on_change = on_change or (lambda: None)
        self.frame = parent

        self.current_customer_id = None
        self._build()
        self.refresh()

    # ==================================================
    # DATE HELPERS — Always DD-MM-YYYY
    # ==================================================
    @staticmethod
    def _fmt_date(d):
        """Convert any stored date format to DD-MM-YYYY for display."""
        if not d:
            return "—"
        s = str(d).strip()
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
            try:
                return datetime.strptime(s, fmt).strftime("%d-%m-%Y")
            except ValueError:
                continue
        return s

    @staticmethod
    def _to_iso_date(d):
        """Convert any input date (DD-MM-YYYY etc.) to YYYY-MM-DD for SQL."""
        if not d:
            return ""
        s = str(d).strip()
        for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
            try:
                return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue
        return s

    # ==================================================
    # UI BUILD
    # ==================================================
    def _build(self):
        f = self.frame

        # ---------- COMPANY SELECTOR ----------
        sel_bar = tk.LabelFrame(f, text="  Select Company  ",
                                font=("Segoe UI", 10, "bold"),
                                padx=10, pady=8, bg=BG, fg=PRIMARY)
        sel_bar.pack(fill=tk.X, padx=10, pady=(6, 3))

        tk.Label(sel_bar, text="Company:", bg=BG,
                 font=("Segoe UI", 9)).pack(side=tk.LEFT)
        self.company_combo = ttk.Combobox(sel_bar, width=38, state="readonly",
                                          font=("Segoe UI", 9))
        self.company_combo.pack(side=tk.LEFT, padx=(5, 15))
        self.company_combo.bind("<<ComboboxSelected>>", self._on_company_select)

        tk.Label(sel_bar, text="From:", bg=BG,
                 font=("Segoe UI", 9)).pack(side=tk.LEFT)
        self.from_entry = tk.Entry(sel_bar, width=12, font=("Segoe UI", 9),
                                   relief=tk.SOLID, bd=1)
        self.from_entry.pack(side=tk.LEFT, padx=(3, 10), ipady=2)

        tk.Label(sel_bar, text="To:", bg=BG,
                 font=("Segoe UI", 9)).pack(side=tk.LEFT)
        self.to_entry = tk.Entry(sel_bar, width=12, font=("Segoe UI", 9),
                                 relief=tk.SOLID, bd=1)
        self.to_entry.pack(side=tk.LEFT, padx=(3, 10), ipady=2)

        tk.Button(sel_bar, text="🔄  Load", bg=ACCENT, fg="white",
                  font=("Segoe UI", 9, "bold"), relief=tk.FLAT,
                  padx=12, pady=4, cursor="hand2",
                  command=self._load_selected).pack(side=tk.LEFT, padx=3)

        tk.Button(sel_bar, text="📄  Statement PDF", bg="#8e44ad", fg="white",
                  font=("Segoe UI", 9, "bold"), relief=tk.FLAT,
                  padx=12, pady=4, cursor="hand2",
                  command=self._generate_statement_pdf).pack(side=tk.RIGHT, padx=3)

        tk.Button(sel_bar, text="🟢  WhatsApp", bg="#25D366", fg="white",
                  font=("Segoe UI", 9, "bold"), relief=tk.FLAT,
                  padx=12, pady=4, cursor="hand2",
                  command=self._whatsapp_share).pack(side=tk.RIGHT, padx=3)

        # ---------- COMPANY DETAILS PANEL ----------
        self.details_frame = tk.LabelFrame(f, text="  Company Details  ",
                                           font=("Segoe UI", 10, "bold"),
                                           padx=10, pady=8, bg=BG, fg=PRIMARY)
        self.details_frame.pack(fill=tk.X, padx=10, pady=3)

        self.details_inner = tk.Frame(self.details_frame, bg=BG)
        self.details_inner.pack(fill=tk.X)

        tk.Label(self.details_inner, text="Select a company above",
                 bg=BG, fg="#7f8c8d", font=("Segoe UI", 10, "italic")).pack(pady=15)

        # ---------- SUMMARY CARDS ----------
        self.summary_frame = tk.Frame(f, bg=BG)
        self.summary_frame.pack(fill=tk.X, padx=10, pady=(3, 3))

        # ---------- TRANSACTIONS TABLE ----------
        table_frame = tk.LabelFrame(f, text="  Transactions (sorted by date)  ",
                                    font=("Segoe UI", 10, "bold"),
                                    padx=8, pady=4, bg=BG, fg=PRIMARY)
        table_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(3, 8))

        cols = ("#", "Date", "Type", "Ref #", "Description", "Debit", "Credit", "Balance")
        self.tree = ttk.Treeview(table_frame, columns=cols, show="headings", height=14)
        widths = {"#": 40, "Date": 100, "Type": 70, "Ref #": 150,
                  "Description": 280, "Debit": 110, "Credit": 110, "Balance": 120}
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=widths[c],
                             anchor="center" if c in ("#", "Date", "Type", "Debit", "Credit", "Balance") else "w")

        self.tree.tag_configure("invoice", foreground="#2c3e50")
        self.tree.tag_configure("payment", foreground="#2980b9")
        self.tree.tag_configure("opening", foreground="#7f8c8d")

        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

    # ==================================================
    # REFRESH
    # ==================================================
    def refresh(self):
        self._load_companies()
        if self.current_customer_id:
            self._load_company_by_id(self.current_customer_id)

    def _load_companies(self):
        customers = self.api.get_customers(include_inactive=True)
        self.company_combo["values"] = [
            f"{c['id']} - {c['company_name']}" for c in customers
        ]

    def _on_company_select(self, event):
        self._load_selected()

    def _load_selected(self):
        sel = self.company_combo.get()
        if not sel:
            return
        try:
            cid = int(sel.split(" - ")[0])
        except (ValueError, IndexError):
            return
        self.current_customer_id = cid
        self._load_company_by_id(cid)

    def _load_company_by_id(self, cid):
        # Convert user input (DD-MM-YYYY) to ISO for API
        df = self._to_iso_date(self.from_entry.get().strip())
        dt = self._to_iso_date(self.to_entry.get().strip())

        customer, transactions = self.api.get_company_transactions(
            cid, date_from=df, date_to=dt)
        if not customer:
            return
        summary = self.api.get_company_ledger_summary(cid, date_from=df, date_to=dt)

        # ---- Details panel ----
        for w in self.details_inner.winfo_children():
            w.destroy()

        row = tk.Frame(self.details_inner, bg=BG)
        row.pack(fill=tk.X, pady=2)

        left = tk.Frame(row, bg=BG)
        left.pack(side=tk.LEFT, fill=tk.X, expand=True)

        tk.Label(left, text=customer["company_name"],
                 bg=BG, font=("Segoe UI", 14, "bold"),
                 fg=PRIMARY).pack(anchor="w")
        info_parts = []
        if customer.get("contact_person"):
            info_parts.append(f"Contact: {customer['contact_person']}")
        if customer.get("phone"):
            info_parts.append(f"Phone: {customer['phone']}")
        if customer.get("address"):
            info_parts.append(f"Address: {customer['address']}")
        tk.Label(left, text="   |   ".join(info_parts) if info_parts else "—",
                 bg=BG, font=("Segoe UI", 9), fg="#7f8c8d").pack(anchor="w")

        status = customer.get("status", "active")
        status_color = SUCCESS if status == "active" else WARN
        tk.Label(left, text=f"  {status.upper()}  ",
                 bg=status_color, fg="white",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(4, 0))

        # ---- Summary cards ----
        for w in self.summary_frame.winfo_children():
            w.destroy()

        opening = summary["opening"]
        invoiced = summary["invoiced"]
        paid = summary["total_paid"]
        net = summary["net_balance"]

        cards = [
            ("Opening Balance", f"Rs. {opening:,.2f}",
             SUCCESS if opening >= 0 else DANGER),
            ("Total Invoiced", f"Rs. {invoiced:,.2f}", PRIMARY),
            ("Total Received", f"Rs. {paid:,.2f}", ACCENT),
            ("Net Balance", f"Rs. {abs(net):,.2f}  "
                            f"({'Receivable' if net >= 0 else 'Payable'})",
             SUCCESS if net >= 0 else DANGER),
        ]
        for i, (label, val, color) in enumerate(cards):
            card = tk.Frame(self.summary_frame, bg=color, width=280, height=80)
            card.grid(row=0, column=i, padx=5, pady=5, sticky="nsew")
            card.pack_propagate(False)
            tk.Label(card, text=label, bg=color, fg="white",
                     font=("Segoe UI", 9)).pack(pady=(12, 2))
            tk.Label(card, text=val, bg=color, fg="white",
                     font=("Segoe UI", 12, "bold")).pack()

        # ---- Transactions table ----
        for r in self.tree.get_children():
            self.tree.delete(r)

        running = opening
        self.tree.insert(
            "", tk.END,
            values=("", "—", "OPENING", "—", "Opening Balance",
                    "", "", f"{running:,.2f}"),
            tags=("opening",))

        for i, t in enumerate(transactions, start=1):
            debit = t["debit"] or 0
            credit = t["credit"] or 0
            running += debit - credit
            type_label = "Invoice" if t["type"] == "invoice" else "Payment"
            tag = (t["type"],)
            self.tree.insert(
                "", tk.END,
                values=(
                    i, self._fmt_date(t["date"]), type_label, t["ref_no"],
                    t["description"],
                    f"{debit:,.2f}" if debit else "",
                    f"{credit:,.2f}" if credit else "",
                    f"{running:,.2f}",
                ),
                tags=tag)

    # ==================================================
    # STATEMENT PDF
    # ==================================================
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

    def _generate_statement_pdf(self):
        if not REPORTLAB_AVAILABLE:
            messagebox.showerror("Missing Library",
                                 "PDF generate karne ke liye reportlab chahiye:\n\n"
                                 "pip install reportlab")
            return
        if not self.current_customer_id:
            messagebox.showwarning("No Company", "Pehle company select karein")
            return

        lh = self._find_letterhead()
        if not lh:
            messagebox.showwarning(
                "Letterhead Missing",
                f"Letterhead image nahi mili!\n\n"
                f"Path: {Path(self.LETTERHEAD_FOLDER).absolute()}\n\n"
                f"Letterhead folder mein 'letterhead.png' (ya .jpg) rakhein.")
            return

        df = self._to_iso_date(self.from_entry.get().strip())
        dt = self._to_iso_date(self.to_entry.get().strip())

        customer, transactions = self.api.get_company_transactions(
            self.current_customer_id, date_from=df, date_to=dt)
        summary = self.api.get_company_ledger_summary(
            self.current_customer_id, date_from=df, date_to=dt)

        if not customer or not summary:
            messagebox.showerror("Error", "Company data load nahi hua")
            return

        safe_name = "".join(ch for ch in customer["company_name"]
                            if ch.isalnum() or ch in " _-").strip().replace(" ", "_")
        default_name = f"Statement_{safe_name}_{datetime.now().strftime('%d%m%Y')}.pdf"

        fp = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")],
            initialfile=default_name)
        if not fp:
            return

        try:
            self._create_statement_pdf(fp, customer, transactions, summary, lh, df, dt)
            messagebox.showinfo("PDF Generated", f"Statement PDF saved:\n{fp}")
            if messagebox.askyesno("WhatsApp Share",
                                    "WhatsApp Desktop pe bhej dein?"):
                self._whatsapp_send_desktop(customer, fp)
        except Exception as e:
            messagebox.showerror("PDF Error", str(e))

    def _create_statement_pdf(self, filepath, customer, transactions, summary,
                              letterhead_path, date_from, date_to):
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
            title=f"Statement - {customer['company_name']}",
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
            fontSize=8, fontName="Helvetica-Bold",
            textColor=colors.white, leading=10)
        style_bar_white_c = ParagraphStyle(
            "BarWC", parent=style_bar_white, alignment=TA_CENTER)
        style_bar_white_r = ParagraphStyle(
            "BarWR", parent=style_bar_white, alignment=TA_RIGHT)
        style_item = ParagraphStyle(
            "ItemC", parent=styles["Normal"],
            fontSize=7, fontName="Helvetica",
            textColor=TEXT_DARK, leading=9)
        style_item_c = ParagraphStyle("ItemCC", parent=style_item, alignment=TA_CENTER)
        style_item_r = ParagraphStyle("ItemCR", parent=style_item, alignment=TA_RIGHT)

        # ---- Modern title ----
        story.append(Paragraph(
            '<font color="#7f8c8d"><b>S T A T E M E N T</b></font>',
            ParagraphStyle("SLabel", parent=styles["Normal"],
                           fontSize=8, fontName="Helvetica-Bold",
                           textColor=TEXT_MUTED, alignment=TA_CENTER, leading=11)))
        story.append(Spacer(1, 1 * mm))
        story.append(Paragraph(
            '<b>ACCOUNT STATEMENT</b>',
            ParagraphStyle("STitle", parent=styles["Normal"],
                           fontSize=16, fontName="Helvetica-Bold",
                           textColor=BRAND_BLUE, alignment=TA_CENTER, leading=20)))
        story.append(Spacer(1, 2 * mm))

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

        # ---- Company header ----
        company_info = f'<b><font size=12 color="#1a1a1a">{customer["company_name"]}</font></b>'
        if customer.get("contact_person"):
            company_info += f'<br/><font size=8 color="#34495e">Contact: {customer["contact_person"]}</font>'
        if customer.get("phone"):
            company_info += f'<br/><font size=8 color="#34495e">Phone: {customer["phone"]}</font>'
        if customer.get("address"):
            company_info += f'<br/><font size=8 color="#34495e">Address: {customer["address"]}</font>'

        df_disp = self._fmt_date(date_from) if date_from else "Start"
        dt_disp = self._fmt_date(date_to) if date_to else datetime.now().strftime("%d-%m-%Y")
        period_str = f"{df_disp}  to  {dt_disp}"

        right_info = (f'<b>Statement Period</b><br/>'
                      f'<font size=8 color="#34495e">{period_str}</font><br/>'
                      f'<b>Generated</b><br/>'
                      f'<font size=8 color="#34495e">{datetime.now().strftime("%d-%m-%Y %H:%M")}</font>')

        header_row = Table(
            [[Paragraph(company_info, styles["Normal"]),
              Paragraph(right_info, ParagraphStyle("r", parent=styles["Normal"],
                                                    alignment=TA_RIGHT, leading=11))]],
            colWidths=[col_w * 0.65, col_w * 0.35])
        header_row.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(header_row)
        story.append(Spacer(1, 3 * mm))

        # ---- Summary cards ----
        sum_val_style = ParagraphStyle("sv", parent=style_item,
                                       alignment=TA_CENTER,
                                       fontName="Helvetica-Bold", fontSize=8.5)
        summary_data = [
            [Paragraph("<b>Opening Balance</b>", style_bar_white_c),
             Paragraph("<b>Total Invoiced</b>", style_bar_white_c),
             Paragraph("<b>Total Received</b>", style_bar_white_c),
             Paragraph("<b>Net Balance</b>", style_bar_white_c)],
            [Paragraph(f"Rs. {summary['opening']:,.2f}", sum_val_style),
             Paragraph(f"Rs. {summary['invoiced']:,.2f}", sum_val_style),
             Paragraph(f"Rs. {summary['total_paid']:,.2f}", sum_val_style),
             Paragraph(f"Rs. {abs(summary['net_balance']):,.2f}", sum_val_style)],
        ]
        summary_table = Table(summary_data, colWidths=[col_w * 0.25] * 4)
        summary_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), BRAND_BLUE),
            ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#f5f6fa")),
            ("GRID", (0, 0), (-1, -1), 0.5, GRID_COLOR),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(summary_table)
        story.append(Spacer(1, 4 * mm))

        # ---- Transactions table ----
        header_cells = [
            Paragraph("Sr", style_bar_white_c),
            Paragraph("Date", style_bar_white_c),
            Paragraph("Type", style_bar_white_c),
            Paragraph("Ref #", style_bar_white),
            Paragraph("Description", style_bar_white),
            Paragraph("Debit", style_bar_white_r),
            Paragraph("Credit", style_bar_white_r),
            Paragraph("Balance", style_bar_white_r),
        ]

        data = [header_cells]
        running = summary["opening"]
        data.append([
            Paragraph("", style_item_c),
            Paragraph("—", style_item_c),
            Paragraph("OPENING", style_item_c),
            Paragraph("—", style_item_c),
            Paragraph("Opening Balance", style_item),
            Paragraph("", style_item_r),
            Paragraph("", style_item_r),
            Paragraph(f"{running:,.2f}", style_item_r),
        ])

        for i, t in enumerate(transactions, start=1):
            debit = t["debit"] or 0
            credit = t["credit"] or 0
            running += debit - credit
            type_label = "Invoice" if t["type"] == "invoice" else "Payment"
            data.append([
                Paragraph(str(i), style_item_c),
                Paragraph(self._fmt_date(t["date"]), style_item_c),
                Paragraph(type_label, style_item_c),
                Paragraph(t["ref_no"] or "-", style_item),
                Paragraph(t["description"] or "-", style_item),
                Paragraph(f"{debit:,.2f}" if debit else "", style_item_r),
                Paragraph(f"{credit:,.2f}" if credit else "", style_item_r),
                Paragraph(f"{running:,.2f}", style_item_r),
            ])

        col_widths = [
            col_w * 0.04,
            col_w * 0.11,
            col_w * 0.08,
            col_w * 0.14,
            col_w * 0.29,
            col_w * 0.11,
            col_w * 0.11,
            col_w * 0.12,
        ]
        row_heights = [8 * mm] + [6.5 * mm] * (len(data) - 1)

        txn_table = Table(data, colWidths=col_widths, rowHeights=row_heights, repeatRows=1)
        txn_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), BRAND_BLUE),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("GRID", (0, 0), (-1, -1), 0.4, GRID_COLOR),
            ("BOX", (0, 0), (-1, -1), 0.8, BRAND_BLUE),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.white, colors.HexColor("#f8f9fb")]),
        ]))
        story.append(txn_table)
        story.append(Spacer(1, 4 * mm))

        # ---- Final balance ----
        net = summary["net_balance"]
        if net >= 0:
            bal_text = f"<b>Net Receivable: Rs. {net:,.2f}</b> (Customer owes this amount)"
        else:
            bal_text = f"<b>Net Payable: Rs. {abs(net):,.2f}</b> (You owe customer this amount)"

        bal_para = Paragraph(bal_text,
                             ParagraphStyle("BalP", parent=styles["Normal"],
                                            fontSize=10, fontName="Helvetica-Bold",
                                            textColor=BRAND_BLUE,
                                            alignment=TA_RIGHT, leading=13))
        bal_table = Table([["", bal_para]], colWidths=[col_w * 0.4, col_w * 0.6])
        bal_table.setStyle(TableStyle([
            ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ("LINEABOVE", (1, 0), (1, 0), 1, BRAND_BLUE),
            ("TOPPADDING", (1, 0), (1, 0), 8),
        ]))
        story.append(bal_table)
        story.append(Spacer(1, 6 * mm))

        # ---- Disclaimer ----
        disclaimer = Paragraph(
            '<i>This is a computer-generated statement and does not '
            'require a physical signature.</i>',
            ParagraphStyle("Disclaimer", parent=styles["Normal"],
                           fontSize=7.5, fontName="Helvetica-Oblique",
                           textColor=TEXT_MUTED,
                           alignment=TA_CENTER, leading=10))
        story.append(disclaimer)

        doc.build(story)

    # ==================================================
    # WHATSAPP DESKTOP
    # ==================================================
    def _whatsapp_share(self):
        if not self.current_customer_id:
            messagebox.showwarning("No Company", "Pehle company select karein")
            return

        if not REPORTLAB_AVAILABLE:
            messagebox.showerror("Missing Library", "pip install reportlab")
            return
        lh = self._find_letterhead()
        if not lh:
            messagebox.showwarning("Letterhead Missing",
                                   "Letterhead folder mein letterhead.png/.jpg rakhein")
            return

        df = self._to_iso_date(self.from_entry.get().strip())
        dt = self._to_iso_date(self.to_entry.get().strip())
        customer, transactions = self.api.get_company_transactions(
            self.current_customer_id, date_from=df, date_to=dt)
        summary = self.api.get_company_ledger_summary(
            self.current_customer_id, date_from=df, date_to=dt)

        safe_name = "".join(ch for ch in customer["company_name"]
                            if ch.isalnum() or ch in " _-").strip().replace(" ", "_")
        default_name = f"Statement_{safe_name}_{datetime.now().strftime('%d%m%Y')}.pdf"

        fp = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")],
            initialfile=default_name)
        if not fp:
            return

        try:
            self._create_statement_pdf(fp, customer, transactions, summary, lh, df, dt)
            self._whatsapp_send_desktop(customer, fp)
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _whatsapp_send_desktop(self, customer, pdf_path):
        if not AUTOMATION_AVAILABLE:
            messagebox.showwarning(
                "Missing Library",
                "WhatsApp automation ke liye:\n\n"
                "pip install pyperclip pyautogui\n\n"
                f"PDF: {pdf_path}\n"
                f"Phone: {customer.get('phone') or 'N/A'}")
            return

        phone = (customer.get("phone") or "").strip()
        if not phone:
            messagebox.showwarning("No Phone", "Customer ka phone number nahi hai")
            return

        digits = "".join(ch for ch in phone if ch.isdigit())
        if digits.startswith("0") and len(digits) == 11:
            digits = "92" + digits[1:]
        elif digits.startswith("3") and len(digits) == 10:
            digits = "92" + digits

        if not messagebox.askyesno(
            "WhatsApp Desktop",
            f"WhatsApp Desktop pe statement bhejin:\n\n"
            f"Customer: {customer['company_name']}\n"
            f"Phone: +{digits}\n"
            f"PDF: {Path(pdf_path).name}\n\n"
            f"⚠ 2-3 seconds wait karein — koi key na dabayein.\n\n"
            f"Continue?"):
            return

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

            pdf_path_win = str(Path(pdf_path).resolve())
            ps_script = (
                'Add-Type -AssemblyName System.Windows.Forms; '
                '$files = New-Object System.Collections.Specialized.StringCollection; '
                f'$files.Add("{pdf_path_win}"); '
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
                "Statement Sent",
                f"Statement sent to +{digits}\n\n"
                f"PDF: {Path(pdf_path).name}")

        except Exception as e:
            messagebox.showerror(
                "WhatsApp Error",
                f"Automation mein error:\n{e}\n\n"
                f"Manual method:\n"
                f"1. WhatsApp Desktop kholein\n"
                f"2. Phone: +{digits}\n"
                f"3. PDF attach karein: {pdf_path}")