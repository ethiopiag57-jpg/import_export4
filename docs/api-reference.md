# T Docs 2.0 — API Reference

Base URL: `/api/v1/` (no trailing slashes).  
Interactive OpenAPI / Swagger UI: `/api/v1/docs` (schema at `/api/v1/schema`).

## Conventions
- **Authentication:** Session cookie (`HttpOnly`) + `X-CSRFToken` header on `POST`, `PUT`, `PATCH`, `DELETE`.
- **Pagination:** Page-numbered (`?page=1&page_size=25`, max `100`), returning `{ count, next, previous, results }`.
- **Optimistic Locking:** Include `"version": <int>` on `PATCH`/`PUT`. Stale versions return `409 Conflict`.
- **Uniform Error Shape:**
  ```json
  {
    "code": "validation_error",
    "message": "Check the fields below",
    "fields": { "lines.0.quantity": ["Must be greater than 0"] }
  }
  ```

## Endpoints by Area

### Health & Auth
- `GET /api/v1/health` — Liveness check
- `GET /api/v1/ready` — Database readiness check
- `GET /api/v1/auth/csrf` — Obtain CSRF token
- `POST /api/v1/auth/login` — Email + password (+ optional `totp_code`); locks after repeated failures
- `POST /api/v1/auth/logout` — End session
- `POST /api/v1/auth/password-reset` — Request reset link (uniform response)
- `POST /api/v1/auth/password-reset/confirm` — Confirm token + `new_password`
- `POST /api/v1/auth/2fa/setup` — Generate TOTP secret + recovery codes
- `POST /api/v1/auth/2fa/enable` — Verify TOTP code and enable 2FA
- `GET /api/v1/me` — Current user, role, company, and CSRF token
- `GET|PATCH /api/v1/company` — Company profile and trade licence settings
- `GET /api/v1/roles` — Available RBAC roles
- `GET /api/v1/users`, `PATCH /api/v1/users/{id}/membership` — Manage company users
- `GET|POST|DELETE /api/v1/invitations`, `POST /api/v1/invitations/accept` — User invitations

### Partners, Catalog & Documents
- `GET|POST /api/v1/partners`, `GET|PATCH|DELETE /api/v1/partners/{id}`
- `GET|POST /api/v1/partners/{id}/banks`, `contacts`, `addresses`, `screen`
- `GET /api/v1/partners/licence-alerts` — Licences expiring within 60 days
- `GET|POST /api/v1/products`, `GET|PATCH|DELETE /api/v1/products/{id}`, `GET /api/v1/products/{id}/photo`
- `POST /api/v1/products/import/preview`, `POST /api/v1/products/import` — CSV/XLSX import
- `GET|POST /api/v1/catalogues`, `POST /api/v1/catalogues/{id}/send`
- `GET|POST /api/v1/attachments`, `GET /api/v1/attachments/{id}/download`
- `GET|POST /api/v1/sequences`, `GET|POST /api/v1/country-rules`

### Sales Flow
- `GET|POST /api/v1/quotations`, `GET|PATCH|DELETE /api/v1/quotations/{id}`
- `GET|POST /api/v1/proformas`, `GET|PATCH|DELETE /api/v1/proformas/{id}`
- `GET|POST /api/v1/sales-orders`, `GET|PATCH|DELETE /api/v1/sales-orders/{id}`
- Workflow actions on quotations/proformas/orders: `POST .../submit`, `approve`, `reject` (`{reason}`), `issue`, `cancel` (`{reason}`), `GET .../pdf`
- Revisions & conversions: `POST /api/v1/quotations/{id}/revise`, `convert` (→ Proforma); `POST /api/v1/proformas/{id}/revise`, `convert` (→ Sales Order)

### Purchasing & Inventory
- `GET|POST /api/v1/supplier-offers`, `GET|POST /api/v1/purchase-orders`, `POST /api/v1/purchase-orders/{id}/submit`, `approve`
- `GET|POST /api/v1/receipts`, `POST /api/v1/receipts/{id}/post`
- `GET|POST /api/v1/warehouses`, `GET|POST /api/v1/lots`
- `GET|POST /api/v1/stock-moves`, `GET /api/v1/stock-moves/balances`, `POST /api/v1/stock-moves/transfer`
- `GET|POST /api/v1/stock-counts`, `POST /api/v1/stock-counts/{id}/approve`, `post`
- `GET|POST /api/v1/tax-rules`, `POST /api/v1/tax-rules/estimate`
- `GET|POST /api/v1/trade-lots`, `GET|POST /api/v1/plot-evidences`

### Shipping, Finance, Costing, Accounting, Tenders
- `GET|POST /api/v1/shipments`, `POST /api/v1/shipments/{id}/status`, `containers`, `charges`, `generate-documents`
- `GET|POST /api/v1/commercial-invoices`, `GET /api/v1/commercial-invoices/{id}/consistency-check`, `POST .../issue`, `GET .../pdf`
- `GET|POST /api/v1/packing-lists`, `GET|POST /api/v1/certificates`
- `GET|POST /api/v1/cost-codes`, `GET|POST /api/v1/freight-rates`, `POST /api/v1/freight-rates/calculate`
- `GET|POST /api/v1/free-time-rules`, `POST /api/v1/free-time-rules/demurrage`
- `GET|POST /api/v1/lcs`, `GET /api/v1/lcs/alerts`
- `GET|POST /api/v1/payments`, `POST /api/v1/payments/{id}/approve`, `GET /api/v1/payments/ageing`
- `GET|POST /api/v1/incentive-claims`
- `GET|POST /api/v1/cost-sheets`, `GET|POST /api/v1/landed-costs`, `POST /api/v1/landed-costs/calculate`
- `GET|POST /api/v1/accounts`, `POST /api/v1/accounts/seed-template`
- `GET|POST /api/v1/periods`, `POST /api/v1/periods/{id}/close`, `reopen`
- `GET|POST /api/v1/journals`, `POST /api/v1/journals/{id}/post`, `reverse`, `GET /api/v1/journals/trial-balance`
- `GET|POST /api/v1/exchange-rates`, `bank-reconciliation`, `tax-codes`, `budgets`
- `GET|POST /api/v1/tenders`, `GET|POST /api/v1/tenders/{id}/tasks`, `POST /api/v1/tenders/{id}/decision`, `convert`

### Automation, Audit, Search & Reports
- `GET|PATCH /api/v1/automation-rules`, `GET /api/v1/automation-runs`, `POST /api/v1/automation-runs/process`, `POST /api/v1/automation-runs/{id}/retry`, `GET /api/v1/automation-runs/summary`
- `GET|POST /api/v1/tasks`, `POST /api/v1/tasks/{id}/complete`, `GET|POST /api/v1/task-templates`, `GET|POST /api/v1/extractions`
- `GET /api/v1/audit-logs`, `GET /api/v1/notifications`, `POST /api/v1/notifications/{id}/read`, `read-all`
- `GET /api/v1/dashboard` — Live KPIs, shipment pipeline, LC/licence deadlines, recent orders
- `GET /api/v1/search?q=...` — Global search across records
- `GET /api/v1/reports/{name}` — `sales-summary`, `export-by-buyer`, `import-summary`, `stock-valuation`, `receivables-ageing`, `trial-balance` (supports `?export=csv` and `?export=xlsx`)
