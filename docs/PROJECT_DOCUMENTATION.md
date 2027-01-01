# T Docs 2.0 — Complete Project Documentation

> **Status:** Development implementation covers all core modules. **Not production-ready** until PostgreSQL concurrency tests, staging security review, backup/restore drills, and accountant sign-off on tax/accounting rules are complete (see `AGENTS.md`).

## Table of Contents
1. [Overview](#1-overview)
2. [Tech Stack & Repository Structure](#2-tech-stack--repository-structure)
3. [System Architecture & Security](#3-system-architecture--security)
4. [Backend Modules](#4-backend-modules)
5. [Database Schema](#5-database-schema)
6. [API Reference](#6-api-reference)
7. [Frontend Screens](#7-frontend-screens)
8. [Core Workflows](#8-core-workflows)
9. [Environment Variables](#9-environment-variables)
10. [Local Development & Testing](#10-local-development--testing)
11. [Deployment, Rollback & Backup Runbook](#11-deployment-rollback--backup-runbook)
12. [Remaining Risks & Compliance Notes](#12-remaining-risks--compliance-notes)

---

## 1. Overview
**T Docs 2.0** is a modular-monolith **Import–Export ERP** built with **Django 5.2 LTS / Django REST Framework** on the backend and **Next.js 15 (React 19, TypeScript, Tailwind CSS)** on the frontend.

It handles the full trade lifecycle in one multi-company system:
- Partner & bank management (buyers, suppliers, sellers, shippers, C&F agents)
- Product catalog, HS codes, weights/CBM, CSV/XLSX import, and customer catalogues
- Export sales flow: **Quotation → Proforma Invoice → Sales Order → Shipment → Commercial Invoice / Packing List / Certificate of Origin**
- Import & purchasing flow: **Supplier Offer → Purchase Order → Goods Receipt → Warehouse Stock Ledger & Import Tax Estimator**
- Finance & costing: **Letters of Credit (LC)**, maker-checker **Payments** (FX gain/loss & FX surrender/retention split), **Cash Incentive Claims**, **Export Cost Sheets**, and **Import Landed Cost**
- Accounting: **Chart of Accounts**, locked **Fiscal Periods**, immutable balanced **Journal Entries**, **Trial Balance**, **Exchange Rates**, **Bank Reconciliation**, **Tax Codes**, and **Budgets**
- **Tenders**, **Outbox-driven Automation & Tasks**, **Audit Log**, **Global Search**, and **Reports** (JSON, CSV, Excel)

---

## 2. Tech Stack & Repository Structure

| Layer | Technology |
|---|---|
| Backend API | Django 5.2 LTS, Django REST Framework, `drf-spectacular` (OpenAPI) |
| Auth & Crypto | Session cookies + CSRF, Argon2 (`argon2-cffi`), RFC 6238 TOTP 2FA, Fernet (`cryptography`) |
| Async & Cache | Celery + Redis 7 |
| Database | PostgreSQL 17 (production/CI), optional SQLite fallback for local dev (`USE_SQLITE_FOR_DEV=1`) |
| Frontend | Next.js 15.3.2 (App Router), React 19, TypeScript 5.8, Tailwind CSS 3.4, `lucide-react` |
| Exports | `openpyxl` (XLSX), CSV, HTML/PDF (`weasyprint` optional system dependency) |
| Deployment | Docker Compose, Gunicorn, Nginx 1.27, non-root containers |
| CI | GitHub Actions (`.github/workflows/ci.yml`) |

```text
import_export4/
├── backend/
│   ├── config/                # settings (base, dev, prod, test), urls.py, celery.py, wsgi.py, asgi.py
│   ├── apps/                  # 16 modular Django apps
│   ├── tests/                 # pytest suite (auth/isolation, sales/shipping, inventory/tax/costing, finance/accounting)
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── app/               # Next.js App Router pages (19 routes)
│       ├── components/        # AppShell, SalesDocManager, shared UI
│       └── lib/               # api.ts (CSRF-aware client), auth.tsx
├── infra/                     # compose.yml, compose.prod.yml, Dockerfile.backend, Dockerfile.frontend, nginx.conf
├── docs/                      # Split docs + this consolidated file
├── .env.example
└── AGENTS.md
```

---

## 3. System Architecture & Security

### Core Invariants
1. **Company Isolation:** Every business table inherits `CompanyScopedModel` (`company` FK, UUID `id`, `created_by`, `version`). `CompanyViewSet` filters every query by `request.company` and `CompanySerializerMixin.validate_same_company()` rejects cross-company foreign keys. Cross-company lookups return `404`.
2. **RBAC (8 Roles):** `company_admin`, `export_manager`, `merchandiser`, `import_officer`, `documentation_officer`, `accounts_officer`, `tender_officer`, and `viewer` (read-only).
3. **Maker-Checker & Approvals:**
   - Sales documents require manager/admin approval; rejecting requires a reason.
   - Payments enforce maker-checker: the creator cannot approve the payment (`403`).
   - Purchase orders above `Company.po_approval_limit` require `company_admin` approval.
4. **Immutability & Snapshots:**
   - Sales documents, commercial invoices, and catalogues store snapshots of partner names/addresses and product SKU/name/HS code/unit so later master-data edits do not alter issued documents.
   - Approved/issued documents cannot be edited or deleted directly; changes create a new `revision` or require cancellation with a reason.
   - `AuditLog`, `StockMove`, and posted `JournalEntry` rows block updates/deletes; corrections use adjustments or reversal entries.
5. **Decimal Precision & Concurrency:**
   - All money, quantity, weight, and rate fields use `Decimal` (no floats), rounded with `ROUND_HALF_UP`.
   - Document numbering (`Sequence`) and stock deductions (`StockMove`) use `transaction.atomic()` + `select_for_update()`.
   - Updates accept `version` and return `409 Conflict` when stale.
6. **Fail-Closed Production Settings:** `config/settings/prod.py` refuses to boot without `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, PostgreSQL credentials, and `FIELD_ENCRYPTION_KEY`.
7. **Bank & Upload Security:** Bank account numbers are Fernet-encrypted at rest and masked for non-finance/non-admin roles. File uploads reject `.svg`/SVG content and oversize files (2 MB images / 5 MB docs), storing files privately behind permission-checked downloads.
8. **Event-Driven Outbox Automation:** Business actions (`sales_order.created`, `invoice.issued`, `payment.approved`) write an `OutboxEvent` with a unique `event_key` inside the same database transaction. `apps.automation.services.process_outbox_events` processes events idempotently to create compliance `Task`s and draft balanced `JournalEntry` records for human review.

---

## 4. Backend Modules

| App | Responsibility | Key Models |
|---|---|---|
| `core` | Multi-company base, RBAC, optimistic locking, crypto, logging, health | `CompanyScopedModel` (abstract), `Incoterms2020`, `DocumentStatus` |
| `accounts` | Companies, email auth (Argon2), 8 roles, invitations, reset, TOTP 2FA | `Company`, `User`, `Membership`, `Invitation`, `PasswordResetToken`, `TwoFactorDevice` |
| `audit` | Immutable audit trail, notifications, idempotent outbox | `AuditLog`, `Notification`, `NotificationPreference`, `OutboxEvent` |
| `documents` | Row-locked numbering, private uploads, dated country rules | `Sequence`, `Attachment`, `CountryRule` |
| `partners` | Buyers, suppliers, sellers, shippers, C&F agents, banks, screening | `Partner`, `PartnerAddress`, `PartnerContact`, `BankAccount`, `ScreeningResult` |
| `catalog` | Products (unique SKU/company), HS codes, CSV/XLSX import, catalogues | `Product`, `Catalogue`, `CatalogueItem`, `CatalogueSendLog` |
| `sales` | Quotations, Proforma Invoices, Sales Orders with revisions & snapshots | `Quotation`, `Proforma`, `SalesOrder` (+ `*Line`) |
| `purchasing` | Supplier offers, POs with approval limits, Goods Receipts | `SupplierOffer`, `PurchaseOrder`, `GoodsReceipt` (+ `*Line`) |
| `inventory` | Warehouses, lots, stock ledger, counts, dated tax rules, EUDR/CBAM | `Warehouse`, `Lot`, `StockMove`, `StockReservation`, `StockCount`, `TaxRule`, `TradeLot`, `PlotEvidence` |
| `shipping` | Shipments, containers, charges, invoices, packing lists, COs | `CostCode`, `FreightRate`, `FreeTimeRule`, `Shipment`, `ShipmentContainer`, `ShipmentLine`, `ShipmentCharge`, `CommercialInvoice`, `PackingList`, `OriginCertificate` |
| `finance` | LCs with deadline alerts, maker-checker payments, FX, incentives | `LetterOfCredit`, `Payment`, `PaymentAllocation`, `IncentiveClaim` |
| `costing` | Export cost sheets & import landed cost allocation | `CostSheet`, `CostSheetLine`, `LandedCostAllocation` |
| `accounting` | COA, fiscal periods, balanced immutable journals, FX, reconciliation | `Account`, `FiscalPeriod`, `JournalEntry`, `JournalLine`, `PostingRule`, `ExchangeRate`, `BankStatementLine`, `TaxCode`, `Budget` |
| `tenders` | Tender register, go/no-go, checklist tasks, bid security, SO conversion | `Tender`, `TenderTask` |
| `automation` | Rule switches, idempotent runs, task templates/tasks, extraction review | `AutomationRule`, `AutomationRun`, `TaskTemplate`, `Task`, `DocumentExtraction` |
| `reports` | Live dashboard KPIs, reports (JSON/CSV/XLSX), global search | No tables (live queries) |

---

## 5. Database Schema

### Shared `CompanyScopedModel` Fields
Every business table (except `accounts.*`, `audit.*`, and `documents.Sequence`) includes:
- `id`: `UUID` (PK, default `uuid4`)
- `company`: `FK → accounts.Company` (`PROTECT`, indexed)
- `created_by`: `FK → accounts.User` (`PROTECT`, nullable)
- `created_at`: `DateTime` (`auto_now_add`, indexed)
- `updated_at`: `DateTime` (`auto_now`)
- `version`: `PositiveInteger` (default `1`, optimistic locking)

### Precision Conventions
- Money / totals: `Decimal(18, 2)`
- Quantities / unit prices / weights: `Decimal(18, 4)` or `(14, 4)`
- Exchange rates / CBM / emissions: `Decimal(18, 6)` or `(14, 6)`

### Core Trade Flow ER Diagram

```mermaid
erDiagram
    Company ||--o{ Membership : has
    User ||--|| Membership : belongs_to
    Company ||--o{ Partner : owns
    Company ||--o{ Product : owns

    Partner ||--o{ Quotation : buyer
    Quotation ||--o{ QuotationLine : lines
    Quotation ||--o{ Proforma : converts_to
    Proforma ||--o{ ProformaLine : lines
    Proforma ||--o{ SalesOrder : converts_to
    Tender ||--o{ SalesOrder : converts_to
    SalesOrder ||--o{ SalesOrderLine : lines

    Partner ||--o{ SupplierOffer : supplier
    SupplierOffer ||--o{ PurchaseOrder : converts_to
    PurchaseOrder ||--o{ PurchaseOrderLine : lines
    PurchaseOrder ||--o{ GoodsReceipt : received_by
    GoodsReceipt ||--o{ GoodsReceiptLine : lines
    Warehouse ||--o{ GoodsReceipt : destination

    SalesOrder ||--o{ Shipment : fulfils
    PurchaseOrder ||--o{ Shipment : fulfils
    Shipment ||--o{ ShipmentContainer : containers
    Shipment ||--o{ ShipmentLine : lines
    Shipment ||--o{ ShipmentCharge : charges
    Shipment ||--o{ CommercialInvoice : invoices
    Shipment ||--o{ PackingList : packing_lists
    Shipment ||--o{ OriginCertificate : certificates

    Proforma ||--o{ LetterOfCredit : backs
    LetterOfCredit ||--o{ CommercialInvoice : settles
    Payment ||--o{ PaymentAllocation : allocates
    CommercialInvoice ||--o{ PaymentAllocation : paid_by
    CommercialInvoice ||--o{ IncentiveClaim : claims

    Warehouse ||--o{ Lot : stores
    Lot ||--o| TradeLot : compliance
    TradeLot ||--o{ PlotEvidence : geolocations
    Warehouse ||--o{ StockMove : ledger
    Product ||--o{ StockMove : moves

    FiscalPeriod ||--o{ JournalEntry : contains
    JournalEntry ||--o{ JournalLine : lines
    Account ||--o{ JournalLine : posts_to
```

### Key Unique & Check Constraints
- `documents.Sequence`: unique `(company, doc_type, year)`
- `catalog.Product`: unique `(company, sku)`; checks `cost >= 0`, `net_wt >= 0`
- `sales.Quotation` / `Proforma` / `SalesOrder`: unique `(company, number, revision)`
- `purchasing.PurchaseOrder`: unique `(company, number, revision)`
- `inventory.Warehouse`: unique `(company, code)`
- `inventory.Lot`: unique `(company, product, warehouse, lot_number)`
- `shipping.CostCode`: unique `(company, code)`
- `shipping.Shipment`: unique `(company, number)`
- `shipping.CommercialInvoice`: unique `(company, number, revision)`
- `finance.LetterOfCredit`: unique `(company, number)`
- `accounting.Account`: unique `(company, code)`
- `accounting.ExchangeRate`: unique `(company, currency, rate_date)`
- `accounting.TaxCode`: unique `(company, code, start_date)`
- `accounting.Budget`: unique `(company, account, period, cost_center)`
- `accounting.JournalEntry`: unique `source_event_key` (nullable)
- `automation.AutomationRun`: unique `(rule, event_key)`

For full field-by-field tables, see `docs/database-schema.md`.

---

## 6. API Reference

- **Base URL:** `/api/v1/` (no trailing slashes)
- **OpenAPI / Swagger UI:** `/api/v1/docs` (schema at `/api/v1/schema`)
- **Auth:** Session cookie (`HttpOnly`) + `X-CSRFToken` header on mutating methods
- **Pagination:** `?page=1&page_size=25` (max `100`) → `{ count, next, previous, results }`
- **Optimistic Locking:** Send `"version": <int>` on `PATCH`/`PUT`; stale version returns `409 Conflict`
- **Uniform Error Shape:** `{ "code": "...", "message": "...", "fields": { ... } }`

### Health, Auth & Company
- `GET /health`, `GET /ready`
- `GET /auth/csrf`, `POST /auth/login`, `POST /auth/logout`
- `POST /auth/password-reset`, `POST /auth/password-reset/confirm`
- `POST /auth/2fa/setup`, `POST /auth/2fa/enable`
- `GET /me`, `GET|PATCH /company`, `GET /roles`
- `GET /users`, `PATCH /users/{id}/membership`
- `GET|POST|DELETE /invitations`, `POST /invitations/accept`

### Partners, Catalog & Documents
- `/partners`, `/partners/{id}/banks|contacts|addresses|screen`, `/partners/licence-alerts`, `/bank-accounts`
- `/products`, `/products/{id}/photo`, `/products/import/preview`, `/products/import`
- `/catalogues`, `/catalogues/{id}/send`
- `/attachments`, `/attachments/{id}/download`, `/sequences`, `/country-rules`

### Sales & Purchasing
- `/quotations`, `/proformas`, `/sales-orders` (+ `submit`, `approve`, `reject`, `issue`, `cancel`, `revise`, `convert`, `pdf`)
- `/supplier-offers`, `/purchase-orders` (+ `submit`, `approve`), `/receipts` (+ `post`)

### Inventory & Shipping
- `/warehouses`, `/lots`, `/stock-moves` (+ `balances`, `transfer`), `/stock-counts` (+ `approve`, `post`)
- `/tax-rules` (+ `estimate`), `/trade-lots`, `/plot-evidences`
- `/shipments` (+ `status`, `containers`, `charges`, `generate-documents`)
- `/commercial-invoices` (+ `consistency-check`, `issue`, `pdf`), `/packing-lists`, `/certificates`
- `/cost-codes`, `/freight-rates` (+ `calculate`), `/free-time-rules` (+ `demurrage`)

### Finance, Costing, Accounting & Tenders
- `/lcs` (+ `alerts`), `/payments` (+ `approve`, `ageing`), `/incentive-claims`
- `/cost-sheets`, `/landed-costs` (+ `calculate`)
- `/accounts` (+ `seed-template`), `/periods` (+ `close`, `reopen`), `/journals` (+ `post`, `reverse`, `trial-balance`)
- `/exchange-rates`, `/bank-reconciliation`, `/tax-codes`, `/budgets`
- `/tenders` (+ `tasks`, `decision`, `convert`)

### Automation, Audit, Search & Reports
- `/automation-rules`, `/automation-runs` (+ `process`, `retry`, `summary`), `/task-templates`, `/tasks` (+ `complete`), `/extractions`
- `/audit-logs`, `/notifications` (+ `read`, `read-all`), `/outbox-events`
- `GET /dashboard`, `GET /search?q=...`
- `GET /reports/{name}` (`sales-summary`, `export-by-buyer`, `import-summary`, `stock-valuation`, `receivables-ageing`, `trial-balance`; supports `?export=csv` and `?export=xlsx`)

---

## 7. Frontend Screens

| Route | Purpose |
|---|---|
| `/` | Root redirect / entry |
| `/login` | Email/password login (+ optional 2FA code) |
| `/dashboard` | Live KPIs, shipment pipeline, LC/licence deadlines, recent orders |
| `/partners` | Buyers, suppliers, sellers, shippers, C&F agents, bank accounts, screening |
| `/products` | Product master, HS codes, weights/CBM, CSV/XLSX import |
| `/catalogues` | Customer catalogues with snapshots and send logs |
| `/sales/quotations` | Quotations CRUD, workflow, revisions, convert → PI |
| `/sales/proformas` | Proforma Invoices CRUD, workflow, revisions, convert → SO |
| `/sales/orders` | Sales Orders CRUD, workflow, fulfilment tracking |
| `/purchasing` | Supplier offers, Purchase Orders, Goods Receipts |
| `/inventory` | Warehouses, lots, stock ledger balances, counts, Import Tax Estimator, EUDR/CBAM |
| `/shipments` | Shipment list & creation |
| `/shipments/[id]` | Shipment detail, timeline, containers, charges, 1-click invoice & packing list generation |
| `/finance` | Letters of Credit, maker-checker Payments, FX splits, Incentive Claims |
| `/accounting` | Chart of Accounts, Fiscal Periods, Journal Entries, Trial Balance, FX, Reconciliation |
| `/tenders` | Tender register, go/no-go, checklist tasks, bid security |
| `/automation` | Rule switches, run pending outbox events, retry, tasks, extraction review |
| `/reports` | Live operational & financial reports with CSV/Excel download |
| `/settings` | Company profile, licences, users, invitations, 2FA setup, audit logs |

**UI Shortcuts:** `Ctrl+K` / `⌘K` opens the Global Command Palette; top-right `+` opens Quick Create; sidebar collapses to icon-rail on desktop and drawer on mobile; light/dark theme toggle supported.

---

## 8. Core Workflows

### Export Flow
1. Create buyer in `/partners` and SKUs in `/products`.
2. Create **Quotation** (`/sales/quotations`) → **Submit** → **Approve**.
3. **Convert → PI**, review/approve, then **Convert → SO**.
4. Create **Shipment** (`/shipments`), advance milestones (`Booked` → `Cleared` → `Departed` → `Arrived` → `Delivered`), and click **1-Click Generate Invoice & Packing List**.
5. Record LCs and inbound **Payments** (`/finance`). A second authorized user must approve each payment (maker-checker).

### Import & Inventory Flow
1. Compare **Supplier Offers**, create/approve **Purchase Order** (`/purchasing`).
2. Post **Goods Receipt** to add stock to the immutable `StockMove` ledger.
3. Monitor balances and run the **Import Tax Estimator** (`/inventory`) using dated `TaxRule` rows.

### Accounting, Automation & Reports
1. Seed default Chart of Accounts, create balanced **Journal Entries**, post or reverse, and inspect the **Trial Balance** (`/accounting`).
2. Run pending automations (`/automation`) to process `OutboxEvent` records into compliance `Task`s and draft `JournalEntry` rows.
3. Download reports as CSV or XLSX from `/reports`.

---

## 9. Environment Variables
Copied from `.env.example` (never commit `.env`):

| Variable | Purpose |
|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.dev` / `prod` / `test` |
| `DJANGO_SECRET_KEY` | Strong 50+ char random secret (required in prod) |
| `DJANGO_DEBUG` | `False` by default |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hostnames |
| `CSRF_TRUSTED_ORIGINS`, `CORS_ALLOWED_ORIGINS` | Allowed frontend origins |
| `DB_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | PostgreSQL connection |
| `USE_SQLITE_FOR_DEV` | `1` to allow SQLite fallback in local dev only |
| `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis / Celery URLs |
| `FIELD_ENCRYPTION_KEY` | Fernet base64 32-byte key for encrypted bank numbers |
| `EMAIL_BACKEND`, `DEFAULT_FROM_EMAIL` | Email backend settings |
| `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SESSION_COOKIE_AGE` | HTTPS/session hardening (`28800` s = 8 h) |
| `NEXT_PUBLIC_API_URL`, `BACKEND_ORIGIN` | Frontend proxy target |

---

## 10. Local Development & Testing

### Optional PostgreSQL & Redis
```powershell
$env:DB_PASSWORD="change-me"
docker compose -f infra/compose.yml up -d
```

### Backend
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
cd backend
..\.venv\Scripts\python.exe manage.py migrate
..\.venv\Scripts\python.exe manage.py seed_demo
..\.venv\Scripts\python.exe manage.py runserver 8000
```
Demo seed logins (dev only):
- Admin: `admin@tdocs.local` / `ChangeMe!2027`
- Accounts Officer: `accounts@tdocs.local` / `ChangeMe!2027`

### Frontend
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```
Open `http://localhost:3000`. Next.js proxies `/api/v1/*` to `BACKEND_ORIGIN`.

### Tests & Build
```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest

cd ..\frontend
npm run build
```
To test against PostgreSQL (recommended / used in CI): set `TEST_USE_POSTGRES=1` with `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`.

---

## 11. Deployment, Rollback & Backup Runbook

### Deploy (Staging / Production)
1. Confirm CI passed on PostgreSQL 17 and frontend build succeeded.
2. Confirm human approval for production release.
3. Take a verified PostgreSQL backup (`pg_dump` + WAL archive check).
4. Pull release images and run expand-first migrations:
   ```powershell
   docker compose -f infra/compose.prod.yml run --rm api python manage.py migrate --noinput
   ```
5. Start updated services:
   ```powershell
   docker compose -f infra/compose.prod.yml up -d
   ```
6. Run `python manage.py check --deploy --fail-level ERROR`.
7. Smoke test `/api/v1/health`, `/api/v1/ready`, login, and one read endpoint.

### Rollback
1. Restore previous image tag and restart `api`, `worker`, `scheduler`, and `web`.
2. Expand-first migrations allow the previous release to keep running safely.
3. For data corruption, restore from backup/PITR to a new instance and verify counts before switching.

### Recovery Targets
- **RPO:** at most **15 minutes** (continuous WAL archiving / PITR).
- **RTO:** within **4 hours** (monthly scheduled restore drill).

---

## 12. Remaining Risks & Compliance Notes
- **All 10 Enterprise Development Sections implemented** across existing Django apps (`accounts`, `core`, `partners`, `catalog`, `purchasing`, `sales`, `shipping`, `inventory`, `accounting`, `automation`) plus new frontend pages (`/platform-admin/*`, `/company/*`, `/imports`, `/exports`, `/cargo`, `/logistics`, `/freight`, `/products/hs-codes`) and pytest test suites.
- **Not yet executed / verified in this sandbox:** `python manage.py migrate`, `pytest`, PostgreSQL 17 concurrency tests, `npm run build` (`node_modules` missing), dependency audits (`pip-audit`, `npm audit`), load testing, and scheduled backup/restore drills.
- Import tax rules (Ethiopia IFS Oct 2026) and country rules (Ethiopia NBE FXD/04/2026, Bangladesh FY27 cash incentives) are stored as **dated data** with `source_document` and `verified_by`. Verify all rates with your customs agent, bank, and accountant before live use.
- External integrations default to `not_configured` (manual mode) until real API credentials and agreements are provided.
- Related docs: `docs/architecture.md`, `docs/database-schema.md`, `docs/api-reference.md`, `docs/user-guide.md`, `docs/runbook.md`, `docs/pm-documentation.md`.
