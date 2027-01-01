# T Docs 2.0 — User Guide

## 1. Navigation & Speed Shortcuts
- **`Ctrl+K` (or `⌘K`):** Opens the Global Command Palette. Type any module name, SKU, buyer name, or document number (`QT-`, `PI-`, `SO-`, `SHP-`, `LC-`) to jump straight to it.
- **Quick Create (`+`):** Top-right button for one-click access to create quotations, partners, products, shipments, POs, or payments.
- **Collapsible Sidebar:** Collapse to icon-rail mode on laptops/desktops, or use the mobile drawer on phones.
- **Theme:** Switch between Light and Dark modes from the top bar or profile menu.

## 2. Export Flow (Zero Retyping)
1. **Partners & Products:** Add buyers under **Partners & Banks** and SKUs under **Products & HS**.
2. **Quotation (`/sales/quotations`):** Create a quotation with product lines, Incoterm, and currency. Click the row to open the **Document Inspector**, then **Submit** → **Approve** (manager/admin). Need changes after approval? Click **Create Revision**.
3. **Proforma & Sales Order:** Click **Convert → PI** on an approved quotation, review/approve the proforma, and click **Convert → SO**.
4. **Shipment & 1-Click Docs (`/shipments`):** Plan a shipment linked to your Sales Order. On the shipment detail page (`/shipments/[id]`), update milestones (`Booked` → `Cleared` → `Departed` → `Arrived` → `Delivered`) and click **1-Click Generate Invoice & Packing List** to create both documents from remaining order quantities.
5. **Finance & Payments (`/finance`):** Record LCs and inbound payments. Note maker-checker control: a different authorized user (e.g., `accounts@tdocs.local` vs `admin@tdocs.local`) must approve each payment. Realised FX gain/loss and dated FX surrender/retention splits are computed automatically.

## 3. Import & Inventory Flow
1. **Purchasing (`/purchasing`):** Compare supplier offers, create a Purchase Order, submit and approve (orders above the company PO limit require `company_admin` approval), and post **Goods Receipts** to add stock to the warehouse ledger.
2. **Inventory & Import Tax (`/inventory`):** View real-time on-hand, reserved, on-hold, available quantities, weighted average cost, and reorder alerts. Use the **Import Tax Estimator** to calculate customs duty, excise, surtax/social welfare levy, VAT, and withholding from dated `TaxRule` records.

## 4. Accounting & Automation
- **Accounting (`/accounting`):** Seed the default Chart of Accounts, create balanced Journal Entries (live Debit/Credit check), post or reverse entries, and view the live Trial Balance.
- **Automation & Tasks (`/automation`):** Click **Run Pending Automations** to process queued outbox events—automatically generating order compliance checklists (`Task`s) and draft balanced `JournalEntry` rows for Accounts review.
- **Reports (`/reports`):** View live operational/financial reports and download as **CSV** or **Excel (.xlsx)**.
