# T Docs 2.0 — Import–Export ERP

T Docs 2.0 is a modular Import–Export ERP built with **Django 5.2 LTS / Django REST Framework** and **Next.js (React, TypeScript, Tailwind CSS)**, designed for PostgreSQL + Redis + Celery in production.

> **Status:** Development implementation complete across all core modules. **Not production-ready** until PostgreSQL concurrency tests, staging security review, backup/restore drills, and accountant approval of tax/accounting rules are completed (see [AGENTS.md](./AGENTS.md)).

## Documentation
- **[Complete Project Documentation (Single File)](docs/PROJECT_DOCUMENTATION.md)** — Everything in one file: architecture, database schema, API, frontend screens, workflows, env vars, testing, and runbook
- [Project Management (PM) Documentation](docs/pm-documentation.md) — Scope, KPIs, RACI, full Epic/User Story backlog, 22-sprint roadmap, risk register, and go-live gate
- [System Architecture](docs/architecture.md) — Module boundaries, security model, and invariants
- [Database Schema](docs/database-schema.md) — All models, fields, constraints, ER diagram, and immutability rules
- [API Reference](docs/api-reference.md) — `/api/v1/` endpoints, pagination, errors, and locking
- [User Guide](docs/user-guide.md) — Export, import, inventory, accounting, and automation workflows
- [Operational Runbook](docs/runbook.md) — Deploy, rollback, and backup/restore procedures

## Architecture

- **`backend/`** — Modular Django REST API under `/api/v1/` (no trailing slashes)
  - `config/settings/`: `base.py`, `dev.py`, `prod.py` (fail-closed: refuses to start without secrets/DB/encryption key), `test.py`
  - `apps/core/`: UUID company-scoped base model, optimistic locking (`version` → HTTP 409), uniform error JSON, pagination, Fernet encryption, structured JSON logging with request IDs, role permissions, `/health` & `/ready`
  - `apps/accounts/`: Email auth (Argon2), session + CSRF, login lockout, password reset (non-enumerating), optional RFC 6238 TOTP 2FA + recovery codes, company settings, invitations, 8 RBAC roles
  - `apps/audit/`: Immutable `AuditLog`, `Notification`, idempotent `OutboxEvent`
  - `apps/documents/`: Atomic `select_for_update` `Sequence` numbering, validated private `Attachment` storage (blocks SVG & oversize uploads), dated `CountryRule` table
  - `apps/partners/`: Buyers, suppliers, sellers, shippers, C&F agents, addresses, contacts, SWIFT-validated encrypted/masked bank accounts, compliance screening, licence expiry alerts
  - `apps/catalog/`: Products (unique SKU per company, HS codes, weights, CBM, margins, reorder inputs, photo upload optional on edit), CSV/Excel import preview & atomic import, catalogues with snapshots & send history
  - `apps/sales/`: Quotations, Proforma Invoices, Sales Orders (revisions, approve/reject with reason, server-calculated totals & amount in words, snapshots, conversion chain, PDF/HTML output)
  - `apps/purchasing/`: Supplier offers, Purchase Orders with role approval limits, Goods Receipts (posts stock moves)
  - `apps/inventory/`: Warehouses, Lots, immutable `StockMove` ledger (negative stock blocked), Stock Counts, dated `TaxRule` import tax estimator (Ethiopia cascading bases), EUDR/CBAM `TradeLot` & `PlotEvidence`
  - `apps/shipping/`: Shipments, containers, timeline, cost codes, freight chargeable qty & demurrage calculators, Commercial Invoices (remaining qty check, frozen issued snapshot, consistency check), Packing Lists, Origin Certificates
  - `apps/finance/`: Letters of Credit + deadline alerts, maker-checker Payments with FX gain/loss & dated FX surrender/retention split, receivables ageing, Cash Incentive claims
  - `apps/costing/`: Export cost sheets (estimate vs actual + target margin price), Import landed cost allocation with rounding reconciliation
  - `apps/accounting/`: Chart of Accounts template, Fiscal Periods (locked close/reopen), balanced immutable Journal Entries with reversal, Trial Balance, Exchange Rates, Bank Reconciliation, Tax Codes, Budgets
  - `apps/tenders/`: Tender register, go/no-go approval, checklist tasks, bid security tracking, win → sales order conversion
  - `apps/automation/`: Per-company rule switches, idempotent run history with retry, task templates & tasks, human-reviewed document extraction records
  - `apps/reports/`: Live dashboard KPIs and operational/financial reports with JSON, CSV (`?export=csv`), and Excel (`?export=xlsx`)
- **`frontend/`** — Next.js App Router (React 19, TypeScript, Tailwind CSS) with responsive sidebar/mobile drawer, light/dark themes, CSRF-aware API client, and screens for every module.
- **`infra/`** — `compose.yml` (dev PostgreSQL 17 + Redis 7), `compose.prod.yml`, non-root `Dockerfile.backend` / `Dockerfile.frontend`, `nginx.conf`.
- **`.github/workflows/ci.yml`** — CI running `check --deploy`, migration check, `pytest` on PostgreSQL 17, and `npm run build`.

## Local Development

### 1. Optional: Start PostgreSQL & Redis
```powershell
$env:DB_PASSWORD="change-me"
docker compose -f infra/compose.yml up -d
```
Without Docker/PostgreSQL locally, `config.settings.dev` explicitly falls back to SQLite when `USE_SQLITE_FOR_DEV=1` and `DB_PASSWORD` is unset.

### 2. Backend
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
cd backend
..\.venv\Scripts\python.exe manage.py migrate
..\.venv\Scripts\python.exe manage.py seed_demo
..\.venv\Scripts\python.exe manage.py runserver 8000
```
Demo login (dev seed only):
- Admin: `admin@tdocs.local` / `ChangeMe!2027`
- Accounts Officer: `accounts@tdocs.local` / `ChangeMe!2027`

OpenAPI schema: `http://127.0.0.1:8000/api/v1/docs`

### 3. Frontend
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```
Open `http://localhost:3000`. Next.js proxies `/api/v1/*` to `BACKEND_ORIGIN` (default `http://127.0.0.1:8000`).

### 4. Tests
```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest
```
To run tests against PostgreSQL in CI/staging, set `TEST_USE_POSTGRES=1` with `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`.

## Notes on Rules & Compliance
- Import tax rules (Ethiopia IFS Oct 2026) and country rules (Ethiopia NBE FXD/04/2026, Bangladesh FY27 cash incentives) are stored as **dated data** with `source_document` and `verified_by`. Confirm every rule with your customs agent, bank, and accountant before live use.
