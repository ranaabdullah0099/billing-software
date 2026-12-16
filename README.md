
# 💼 Billing & Accounts Management Software

A professional, offline billing and accounts management system built in Python for small businesses, schools, shops, and service providers.

![Python](https://img.shields.io/badge/Python-3.10+-blue?logo=python&logoColor=white)
![Tkinter](https://img.shields.io/badge/GUI-Tkinter-green)
![SQLite](https://img.shields.io/badge/Database-SQLite-orange)
![Platform](https://img.shields.io/badge/Platform-Windows-blue)

---

## ✨ Features

### 🏠 Dashboard

- Real-time overview: **Total Sales**, **Total Received**, **Receivable**, **Total Expenses**, **Net Profit**
- Auto-refresh jab bhi invoice/payment/expense add ho

### 👥 Customers

- Company Name, Contact Person, Phone, Address
- **Opening Balance** with **Receivable (Lena hai)** / **Payable (Dena hai)**
- **Active / Inactive** status toggle
- Live **search** (company/contact/phone)
- **Show Inactive** checkbox filter
- **Edit** (double-click row)
- **Delete** (protected — agar invoices/payments hain to block)
- **Import / Export CSV**
- Duplicate name prevention (case-insensitive)

### 📦 Products

- Product Name, Rate, Unit (pcs/kg/litre/box/meter)
- Active / Inactive status
- Search + Show Inactive filter
- Edit / Delete
- Duplicate prevention
- **Rate protection** — agar product kisi invoice mein use ho to delete block

### 🧾 Invoice

- **Auto Invoice Number** (`INV-YYYYMMDDHHMMSS`)
- **Date format: DD-MM-YYYY**
- Bill To customer selector
- Dynamic product items table (Sr No | Item Description | Quantity | Price | Total)
- **Discount** support
- **Save as Draft** / **Update** / **Finalize**
- **Final invoice bhi edit ho sakti hai** (auto-reopen as draft)
- **Delete invoice** (balance auto-update)
- **Professional PDF**:
  - Modern title: `I N V O I C E` + **BILLING INVOICE** + blue accent line
  - Company **letterhead** as full-page background
  - Blue **BILL TO** + **INVOICE NO.** + **DATE** bars
  - Full-border items table (**dynamic rows** — no extra empty rows)
  - Bottom: Note (left) + Totals (right)
  - **No signature line** — computer-generated disclaimer
  - No "Draft/Final" badge on PDF
- **WhatsApp Share**:
  - Toolbar **🟢 WhatsApp** button
  - Right-click draft → **🟢 Send on WhatsApp**
  - PDF auto-save → `invoices_pdf/` folder
  - WhatsApp Desktop automation (Ctrl+N → number → PDF attach → send)
- Invoice create hote hi customer ke **Receivable** mein auto-add

### 💰 Customer Payments (Wasooli)

- Customer + Amount + **Posted Date** + **Payment Method** (Cash / Bank Transfer / Cheque / Online / Other) + Notes
- **Real-time balance preview** (green = Receivable, red = Payable)
- Edit (double-click row) + Delete
- Balance turant update hota hai

### 💸 Expenses

- Date + Category (Rent / Salary / Utilities / Transport / Purchase / Stationery / Repair / Other) + Details + Amount
- Add / Edit / Delete
- Search + Refresh
- Live **Total Expenses** display

### 📊 Reports (with Date Range Filter)

- **Quick filters:** Today / This Week / This Month / This Year / All Time
- **Manual** From–To dates
- **5 Reports:**
  1. **📈 Profit & Loss Summary** — cards + Net Profit + detailed breakdown
  2. **👥 Customer Ledger** — Opening / Sales / Paid / Balance per customer
  3. **🧾 Invoice Report** — Date-wise with Draft/Final status
  4. **💰 Payments Report** — Method-wise breakdown with %
  5. **💸 Expense Report** — Category-wise cards + full list
- **Export CSV** har report ke liye

### 🏢 Company Ledger (Statement)

- Select company → full details + summary cards
- **Transactions table** (date-sorted, `DD-MM-YYYY` format):
  - Opening balance row
  - Every **Invoice** (Debit) + **Payment** (Credit)
  - **Running Balance** column
- **Date range filter** (auto-normalize input format)
- **📄 Statement PDF** — same letterhead style, modern title, dynamic table
  - Company details + Statement period
  - Summary cards (Opening / Invoiced / Received / Net)
  - Transactions with running balance
  - Net Receivable / Payable line
  - Computer-generated disclaimer
- **🟢 WhatsApp Share** — automated:
  - PDF save
  - WhatsApp Desktop open
  - `Ctrl+N` new chat
  - Phone number paste + Enter
  - PDF attach + Send

---

## 🛠️ Tech Stack

| Layer                    | Technology            |
| ------------------------ | --------------------- |
| **GUI**            | Tkinter / ttk         |
| **Database**       | SQLite 3              |
| **PDF Generation** | ReportLab             |
| **Image Handling** | Pillow (PIL)          |
| **Automation**     | pyperclip + pyautogui |
| **Packaging**      | PyInstaller           |

---

## 📁 Project Structure
