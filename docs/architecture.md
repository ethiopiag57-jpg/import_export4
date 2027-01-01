# T Docs 2.0 — System Architecture

## 1. Overview
T Docs 2.0 is a modular-monolith Import–Export ERP built with:
- **Backend:** Django 5.2 LTS + Django REST Framework (`/api/v1/`, no trailing slashes)
- **Frontend:** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS
- **Database & Cache (Production/CI):** PostgreSQL 17, Redis 7, Celery workers + beat scheduler
- **Local Dev Fallback:** Explicit `USE_SQLITE_FOR_DEV=1` in `config.settings.dev` when PostgreSQL is unavailable locally

## 2. Backend Module Map (`backend/apps/`)

| App | Responsibility | Key Models |
|---|---|---|
| `core` | Multi-company isolation, RBAC, optimistic locking, crypto, logging, health | `CompanyScopedModel`, `CompanyViewSet`, `RolePermission` |
| `accounts` | Companies, email auth (Argon2), 8 roles, invitations, reset, 2FA TOTP | `Company`, `User`, `Membership`, `Invitation`, `TwoFactorDevice` |
| `audit` | Immutable audit trail, in-app notifications, idempotent event outbox | `AuditLog`, `Notification`, `OutboxEvent` |
| `documents` | Row-locked numbering, validated private uploads, dated country rules | `Sequence`, `Attachment`, `CountryRule` |
| `partners` | Buyers, suppliers, sellers, shippers, C&F agents, encrypted/masked banks, screening | `Partner`, `PartnerAddress`, `PartnerContact`, `BankAccount`, `ScreeningResult` |
| `catalog` | Products (unique SKU/company), HS codes, margins, CSV/XLSX import, catalogues | `Product`, `Catalogue`, `CatalogueItem`, `CatalogueSendLog` |
| `sales` | Quotations, Proforma Invoices, Sales Orders with revisions & snapshots | `Quotation`, `Proforma`, `SalesOrder` (+ `*Line`) |
| `purchasing` | Supplier offers, POs with role approval limits, Goods Receipts | `SupplierOffer`, `PurchaseOrder`, `GoodsReceipt` (+ `*Line`) |
| `inventory` | Warehouses, lots, immutable stock ledger, stock counts, dated tax rules, EUDR/CBAM | `Warehouse`, `Lot`, `StockMove`, `StockCount`, `TaxRule`, `TradeLot`, `PlotEvidence` |
| `shipping` | Shipments, containers, timeline, charges, Commercial Invoices, Packing Lists, COs | `Shipment`, `CommercialInvoice`, `PackingList`, `OriginCertificate`, `CostCode`, `FreightRate`, `FreeTimeRule` |
| `finance` | LCs with deadline alerts, maker-checker payments, FX gain/loss, incentives | `LetterOfCredit`, `Payment`, `PaymentAllocation`, `IncentiveClaim` |
| `costing` | Export cost sheets (estimate vs actual, target price), import landed cost | `CostSheet`, `CostSheetLine`, `LandedCostAllocation` |
| `accounting` | Chart of accounts, locked fiscal periods, balanced immutable journals, trial balance | `Account`, `FiscalPeriod`, `JournalEntry`, `JournalLine`, `PostingRule`, `ExchangeRate`, `BankStatementLine`, `TaxCode`, `Budget` |
| `tenders` | Tender register, go/no-go approval, checklist tasks, bid security, SO conversion | `Tender`, `TenderTask` |
| `automation` | Per-company rule switches, idempotent outbox processor, order checklists | `AutomationRule`, `AutomationRun`, `TaskTemplate`, `Task`, `DocumentExtraction` |
| `reports` | Dashboard KPIs, operational/financial reports (JSON/CSV/XLSX), global search | `dashboard_view`, `report_view`, `global_search_view` |

## 3. Core Invariants & Security Controls
1. **Company Isolation:** Every business table inherits `CompanyScopedModel` (`company` FK, UUID `id`, `created_by`, `version`). `CompanyViewSet` filters every query by `request.company` (resolved via `CompanyContextMiddleware` and `ensure_company_context`), and `CompanySerializerMixin.validate_same_company()` rejects cross-company foreign keys. Cross-company lookups return `404`.
2. **RBAC (8 Roles):** `company_admin`, `export_manager`, `merchandiser`, `import_officer`, `documentation_officer`, `accounts_officer`, `tender_officer`, and `viewer` (strictly read-only).
3. **Maker-Checker & Approvals:**
   - Sales documents require manager/admin approval; rejecting requires a reason.
   - Payments enforce maker-checker: the user who created a payment cannot approve it (`403`).
   - POs above `Company.po_approval_limit` require `company_admin` approval.
4. **Immutability & Snapshots:**
   - Sales documents, invoices, and catalogues store snapshots of partner names/addresses and product SKU/name/HS code/unit.
   - Approved/issued documents cannot be edited or deleted directly; changes create a new `revision` or require cancellation with a reason.
   - `AuditLog`, `StockMove`, and posted `JournalEntry` records block updates/deletes; corrections use adjustments or reversal entries.
5. **Precision & Concurrency:**
   - All money, quantity, weight, and rate fields use `Decimal` (no floats).
   - Document numbering (`Sequence`) and stock deductions (`StockMove`) use `transaction.atomic()` + `select_for_update()`.
   - Updates accept `version` and return `409 Conflict` if stale.
6. **Fail-Closed Production Settings:** `config/settings/prod.py` refuses to boot without `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, PostgreSQL credentials, and `FIELD_ENCRYPTION_KEY`.
7. **File & Bank Security:** Bank account numbers are encrypted at rest with Fernet and masked for non-finance/non-admin roles. Uploads reject `.svg`/SVG content and files exceeding size limits (2 MB images / 5 MB docs), storing files in private storage with permission-checked downloads.

## 4. Event-Driven Trade Automation
Business actions (`sales_order.created`, `invoice.issued`, `payment.approved`) write an `OutboxEvent` with a unique `event_key` inside the same database transaction. `apps.automation.services.process_outbox_events` processes pending events idempotently to generate order compliance tasks and draft balanced `JournalEntry` records for human review.
