# T Docs 2.0 — Project Management (PM) Documentation

**Project:** T Docs 2.0 Import–Export ERP  
**Version:** 1.0  
**Target Stack:** Django 5.2 LTS + DRF, Next.js (App Router, React, TypeScript), PostgreSQL 17, Redis 7, Celery  

---

## 1. Executive Summary & Success Metrics

T Docs 2.0 replaces the legacy Laravel 5.8 / PHP 7.4 / MySQL system to fix missing controllers, lack of company-level isolation, text-stored numbers/dates, missing foreign keys, and broken proforma/catalogue flows.

### Core Project Goals & KPIs

| Goal | Measure of Success |
|---|---|
| Enter data once | Zero retyping of items between Quotation, Proforma, Sales Order, Commercial Invoice, Packing List, and Certificate of Origin |
| Faster documents | Proforma invoice ready in under 5 minutes |
| Fewer errors | Totals, weights, CBM, taxes, and FX splits calculated on the server using `Decimal` |
| Safe data | Company-level isolation on every query; immutable audit trail for login, permissions, approvals, money, and stock |
| Full trade cycle | End-to-end Export, Import, Tender, Shipment, LC/Payment, Costing, and Double-Entry Accounting |
| Performance & SLA | 95% of API reads < 500 ms; PDF < 10 s for 200 lines; 99.5% availability; RPO ≤ 15 min, RTO ≤ 4 hrs |

---

## 2. Scope Matrix

### In Scope (Release 1 — Implemented Core)
- **Access & Settings:** Users, companies, 8 RBAC roles, invitations, password reset, optional 2FA, numbering sequences, immutable audit log, dated country rules.
- **Partners & Catalog:** Buyers, suppliers, sellers, shippers, C&F agents, encrypted/masked bank accounts, compliance screening, licence alerts, products (HS codes, weights, CBM, margins, Excel/CSV import), catalogues with send history.
- **Sales & Purchasing:** Quotations (revisions, approvals), Proformas, Sales Orders, Supplier Offers, Purchase Orders (role approval limits), Goods Receipts.
- **Inventory & Compliance:** Warehouses, lots, immutable stock ledger, stock counts, dated import tax estimator (Ethiopia cascading bases), EUDR plot evidence & CBAM emissions tracking.
- **Shipping, Finance, Costing & Accounting:** Shipments, containers, timeline, 1-click Commercial Invoice + Packing List, consistency checks, Origin Certificates, LCs + deadline alerts, maker-checker Payments with FX gain/loss & surrender/retention split, Cash Incentives, Export Cost Sheets, Import Landed Cost, Chart of Accounts, Fiscal Periods, balanced immutable Journal Entries, Trial Balance.
- **Tenders, Automation & BI:** Tender register, go/no-go, checklists, bid security, win → SO conversion, outbox automation, executive dashboard, CSV/XLSX reports.

### Out of Scope for Version 1
- Payroll, factory production planning, and direct API filing with external customs/bank systems.

### Planned Later Releases (R2 / R3)
- **Release 2:** OCR/AI Smart Document Reading (LC, B/L, supplier invoice), HS Code Assistant, Automated Document Checker, Buyer & Supplier Portal, Carrier Container Tracking, E-Signature, Cost Simulator.
- **Release 3:** Ask-Your-Data NLQ, Forecasting, Electronic Bill of Lading (e-B/L).

---

## 3. Roles & RACI Matrix

| Role | Primary Responsibilities | System Access |
|---|---|---|
| **Company Admin** | Users, roles, company settings, numbering, automation rules | Full access within own company |
| **Export Manager** | Approves quotations, proformas, sales orders, tenders, stock counts | Sales, shipping, approvals |
| **Merchandiser** | Products, catalogues, quotations | Create & edit own sales/catalog work |
| **Import Officer** | Supplier offers, purchase orders, goods receipts, clearance | Import & purchasing modules |
| **Documentation Officer** | Commercial invoices, packing lists, origin certificates, shipments | Create & issue shipping docs |
| **Accounts Officer** | LCs, payments (maker-checker), incentives, journals, trial balance, tax rules | Finance & accounting modules |
| **Tender Officer** | Tenders, checklists, bid tracking | Tender module |
| **Viewer / Auditor** | Review operations, audit logs, and reports | Strictly read-only (`403` on writes) |

---

## 4. Product Backlog (Epics & User Stories)

Priority: **M** = Must Have, **S** = Should Have, **C** = Could Have. Story points use Fibonacci scale (`1, 2, 3, 5, 8, 13`).

### Epic A: Access & Company Setup (31 pts)
- **A-01 (M, 3 pts):** Secure email/password login, lockout after repeated failures, session logout.
- **A-02 (M, 2 pts):** Expiring one-time password reset with uniform response for unknown emails.
- **A-03 (M, 3 pts):** Admin email invitations with role and expiry.
- **A-04 (M, 8 pts):** Server-enforced roles and company isolation on every endpoint.
- **A-05 (M, 3 pts):** Company settings (address, BIN, ERC, IRC, TIN, NBE account, signature).
- **A-06 (M, 5 pts):** Unique document number formats per company/type/year under concurrent saves.
- **A-07 (M, 5 pts):** Immutable activity/audit log (who, when, before, after).
- **A-08 (S, 5 pts):** Optional TOTP two-factor authentication + recovery codes.

### Epic B: Business Partners & Banks (19 pts)
- **B-01 (M, 3 pts):** Buyer profiles with addresses, contacts, tax ID, country, notes.
- **B-02 (M, 3 pts):** Seller & shipper profiles (BIN/VAT, ERC, IRC with dates).
- **B-03 (M, 2 pts):** C&F agent records (port, alphanumeric registration, contacts).
- **B-04 (M, 3 pts):** Bank records with SWIFT validation and role-based account masking.
- **B-05 (M, 3 pts):** Search, filters, and paged partner results.
- **B-06 (S, 3 pts):** Duplicate warnings on matching name, email, or tax ID.
- **B-07 (S, 3 pts):** Licence expiry alerts at 60, 30, and 7 days before expiry.

### Epic C: Products & Catalogues (35 pts)
- **C-01 (M, 5 pts):** Product records (unique SKU, HS & BD HS codes, unit, net/gross weight, CBM, costs, incentive %).
- **C-02 (M, 3 pts):** Product photos (JPG, PNG, WebP ≤ 2 MB, server-verified; SVG blocked).
- **C-03 (M, 1 pt):** Edit product without re-uploading photo; old file removed only when replaced.
- **C-04 (S, 8 pts):** Excel/CSV import with preview, row errors, and atomic commit (no partial import).
- **C-05 (M, 5 pts):** Catalogues with MOQ, price, currency, and product snapshots.
- **C-06 (M, 5 pts):** Shareable catalogue output.
- **C-07 (M, 5 pts):** Email catalogue to chosen recipients with send history.
- **C-08 (S, 3 pts):** Margin view (cost, packing, selling price, margin %).

### Epic D: Sales Documents (42 pts)
- **D-01 (M, 8 pts):** Quotations with product lines, validity, Incoterms 2020, currency.
- **D-02 (M, 3 pts):** Manager approve/reject (reason required on reject).
- **D-03 (M, 5 pts):** Document revisions (new version number; old revision read-only).
- **D-04 (M, 5 pts):** Convert quotation to proforma invoice keeping bi-directional link.
- **D-05 (M, 8 pts):** Proforma invoice with ports, shipping method, delivery date, payment terms, bank.
- **D-06 (M, 5 pts):** Server-calculated totals (qty × price, freight, insurance, discount, amount in words).
- **D-07 (M, 5 pts):** Sales order from accepted proforma tracking ordered, shipped, and remaining qty.
- **D-08 (M, 3 pts):** Order confirmation PDF/HTML output.

### Epic E & F: Shipping Documents & Customs (56 pts)
- **E-01 (M, 8 pts):** Commercial invoice from shipment (refuses qty > remaining order qty).
- **E-02 (M, 8 pts):** Packing list (cartons, net/gross weight, CBM, shipping marks).
- **E-03 (S, 5 pts):** Certificate of origin data preparation.
- **E-04 (M, 8 pts):** Consistency check flagging mismatches across LC, invoice, and packing list.
- **E-05 (M, 5 pts):** Frozen issued invoice output (never regenerated differently).
- **E-06 (M, 3 pts):** Private file attachments with permission-checked downloads.
- **F-01–F-05 (19 pts):** Shipment planning (mode, vessel/flight, ETD/ETA, ports), multi-container/seal details, milestone timeline, C&F charges, and delay flags.

### Epic G & H: Import, Purchasing, LC & Payments (45 pts)
- **G-01–G-04 (26 pts):** Supplier offer comparison, POs with role approval limits, partial goods receipts with shortage/damage notes, landed cost allocation by value/weight/CBM.
- **H-01–H-05 (19 pts):** LC tracking, expiry/shipment alerts, partial payments with FX rate & balance, cash incentive tracking, 30/60/90+ day receivables ageing.

### Epic I & J: Tenders, Dashboard & Reports (39 pts)
- **I-01–I-05 (18 pts):** Tender register, owner/due-date checklists, bid security tracking, go/no-go approval, win → sales order conversion.
- **J-01–J-04 (21 pts):** Real-time dashboard, export/import reports, CSV/Excel exports, in-app notifications.

### Epic K–N: Automation, Compliance & Portals (86 pts)
- **K-01–K-04 (18 pts):** Per-company automation switches, order task lists, escalation, retryable failed runs.
- **M-01–M-05 (34 pts):** Partner sanctions screening, required-document rules, EUDR plot evidence, FX proceeds surrender/retention, dated country rules.
- **L-01–L-03 & N-01–N-02 (34 pts, R2/R3):** Assisted extraction records, HS suggestions, ask-your-data, buyer/supplier portals.

### Epic P & Q: Costing, Accounting & Inventory Control (151 pts)
- **P-01–P-12 (91 pts):** Pre-quote cost sheet, estimate vs actual per shipment, landed cost allocation, Chart of Accounts template, automatic balanced journal drafts, manual journals, FX gain/loss, bank reconciliation, period close/reopen, financial reports, budgets, opening balances.
- **Q-01–Q-09 (60 pts):** Cost codes, freight calculation by mode (Air volumetric, Sea LCL W/M, FCL, Road), demurrage/detention tiers & alerts, dated import tax estimates, warehouse/lot stock moves, weighted average valuation, stock counts, reorder suggestions.

---

## 5. Delivery Roadmap (22 Two-Week Sprints)

| Sprints | Phase | Deliverables | Exit Gate |
|---|---|---|---|
| 1 | Discovery | Confirm rules, sample documents, screen designs | Scope sign-off |
| 2–3 | Foundation | Login, roles, company isolation, partners, audit | Company isolation tests pass |
| 4–5 | Catalog & Tasks | Products, Excel/CSV import, catalogues, tasks | Real product file imported |
| 6–8 | Sales & Docs | Quotations, proformas, sales orders, PDFs | Quotation-to-order flow verified |
| 9–11 | Ops & Compliance | Purchasing, inventory, shipping, compliance | 1 export & 1 import flow completed |
| 12–15 | Finance & Acct | LC, payments, costing, journals, trial balance | Trial balance agrees with accountant tests |
| 16–17 | Tenders & BI | Tenders, dashboard, reports, automation | Deadlines & dashboards verified |
| 18–19 | Hardening | Legacy data migration rehearsal, OWASP, k6 load | Reconciled trial migration |
| 20–22 | Go-Live | UAT, staff training, backup/restore drill, cutover | Sign-off & restore test passed |

---

## 6. Risk Register

| Risk | Impact | Mitigation |
|---|---|---|
| Unclear document templates | Rework | Collect real buyer/bank samples before print sign-off |
| Dirty legacy MySQL data | Migration delay | Profile early, convert text to `Decimal`/dates, report bad rows |
| Changing customs / FX / incentive rules | Wrong calculations | Stored as dated `TaxRule` / `CountryRule` records with source & verifier |
| Inventory & accounting edge cases | Ledger mismatch | Immutable ledgers, `select_for_update()` locks, accountant test cases |
| Concurrency under SQLite | False confidence | Run CI & staging tests on PostgreSQL 17 (`TEST_USE_POSTGRES=1`) |

---

## 7. Definition of Done & Go-Live Checklist

### Per-Feature Definition of Done
- Server-side validation, RBAC permission check, and company isolation enforced.
- `pytest` covers success, invalid input, wrong role (`403`), and cross-company lookup (`404`).
- Frontend builds cleanly (`tsc --noEmit` / `npm run build`), works on phone & desktop, and handles loading/empty/error states.
- Migrations and docs updated; never claim a check passed unless run after the final edit.

### Go-Live Readiness Gate
- [ ] PostgreSQL 17 + Redis 7 + Celery + Nginx production stack deployed via `infra/compose.prod.yml`.
- [ ] `python manage.py check --deploy --fail-level ERROR` passes with HTTPS, HSTS, and secure cookies.
- [ ] Dependencies audited (`pip-audit`, `npm audit` — upgrade `next` from `15.3.2` for CVE-2025-66478).
- [ ] Accountant and customs agent have verified all `TaxRule`, `CountryRule`, and Chart of Accounts templates.
- [ ] Opening balances imported and Trial Balance verified.
- [ ] Automated daily backup + WAL PITR restore drill tested (RPO ≤ 15 min, RTO ≤ 4 hrs).
