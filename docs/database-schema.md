# T Docs 2.0 — Database Schema Reference

This document describes the relational schema defined in `backend/apps/*/models.py`.

## 1. Shared Conventions

### `CompanyScopedModel` (abstract base)
Almost every business table inherits from `apps.core.models.CompanyScopedModel`:

| Field | Type | Notes |
|---|---|---|
| `id` | `UUID` (PK) | Default `uuid4`, not editable |
| `company` | `FK → accounts.Company` | `PROTECT`, indexed (`db_index=True`). Enforces company isolation |
| `created_by` | `FK → accounts.User` | `PROTECT`, nullable |
| `created_at` | `DateTime` | `auto_now_add`, indexed |
| `updated_at` | `DateTime` | `auto_now` |
| `version` | `PositiveInteger` | Default `1`, used for optimistic locking (`409 Conflict` on stale writes) |

### Numeric Precision
- Money / totals: `DecimalField(max_digits=18, decimal_places=2)`
- Quantities / unit prices / weights: `DecimalField(max_digits=18, decimal_places=4)` or `(14, 4)`
- Exchange rates / CBM / emissions: `DecimalField(max_digits=18, decimal_places=6)` or `(14, 6)`
- Rounding helper: `ROUND_HALF_UP` via `round_money`, `round_qty`, `round_rate`

### Shared Enums
- **`Incoterms2020`**: `EXW`, `FCA`, `CPT`, `CIP`, `DAP`, `DPU`, `DDP`, `FAS`, `FOB`, `CFR`, `CIF`
- **`DocumentStatus`**: `draft`, `submitted`, `approved`, `issued`, `revised`, `closed`, `cancelled`

### Immutability Rules
- **`audit.AuditLog`**: Append-only. `save()` on update and `delete()` raise `PermissionDenied`.
- **`inventory.StockMove`**: Append-only ledger. `save()` on update and `delete()` raise `PermissionDenied`.
- **`accounting.JournalEntry`**: `delete()` raises `PermissionDenied` when `status != "draft"`. Corrections use reversal entries (`reversed_by_entry`).

---

## 2. Core Trade Flow ER Diagram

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

---

## 3. Models by App

### 3.1 `accounts` (Auth, Tenant, RBAC)
Does **not** inherit `CompanyScopedModel`.

| Model | Key Fields | Constraints / Notes |
|---|---|---|
| `Company` | `id`, `name`, `address`, `country` (`ET`), `email`, `phone`, `base_currency` (`ETB`), `bin`, `erc_no`, `erc_date`, `irc_no`, `irc_date`, `tin`, `trade_licence_no`, `trade_licence_expiry`, `nbe_account_no`, `logo_file_key`, `signature_name`, `po_approval_limit` (`50000.00`), `misc_cost_approval_limit` (`500.00`), `version` | Root tenant table |
| `User` | `id`, `email` (unique, indexed), `name`, `is_active`, `is_staff`, `password` | `USERNAME_FIELD = "email"` |
| `Membership` | `id`, `user` (1:1 → `User`), `company` (FK → `Company`), `role`, `is_active` | 8 roles: `company_admin`, `export_manager`, `merchandiser`, `import_officer`, `documentation_officer`, `accounts_officer`, `tender_officer`, `viewer` |
| `Invitation` | `id`, `company`, `email`, `role`, `token_hash` (unique), `invited_by`, `expires_at`, `accepted_at` | Stores hashed invite token |
| `PasswordResetToken` | `id`, `user`, `token_hash` (unique), `expires_at`, `used_at` | Stores hashed reset token |
| `TwoFactorDevice` | `id`, `user` (1:1), `secret_encrypted`, `is_enabled`, `recovery_codes_hashed` (JSON) | RFC 6238 TOTP secret encrypted at rest |

### 3.2 `audit` (Audit Trail, Notifications, Outbox)
Does **not** inherit `CompanyScopedModel`.

| Model | Key Fields | Constraints / Notes |
|---|---|---|
| `AuditLog` | `id`, `company`, `actor`, `action`, `object_type`, `object_id`, `before` (JSON), `after` (JSON), `request_id`, `at` | Immutable. Index: `(company, object_type, object_id)` |
| `Notification` | `id`, `company`, `user`, `title`, `message`, `level` (`info`/`warning`/`urgent`), `link`, `is_read`, `created_at` | Ordered by `-created_at` |
| `NotificationPreference` | `user` (1:1), `email_enabled`, `in_app_enabled`, `deadline_days_before` (`7`) | Per-user alert preferences |
| `OutboxEvent` | `id`, `company`, `event_type`, `event_key` (unique), `payload` (JSON), `status` (`pending`/`processed`/`failed`), `attempts`, `last_error`, `processed_at` | Idempotent event outbox |

### 3.3 `documents` (Numbering, Attachments, Country Rules)

| Model | Inherits Base | Key Fields | Constraints / Notes |
|---|---|---|---|
| `Sequence` | No | `id`, `company`, `doc_type`, `prefix`, `year`, `last_number`, `padding` (`5`) | Unique `(company, doc_type, year)` (`uniq_sequence_company_type_year`) |
| `Attachment` | Yes | `object_type`, `object_id`, `original_name`, `file_key` (unique), `mime_type`, `size_bytes`, `uploaded_by` | Index: `(company, object_type, object_id)` |
| `CountryRule` | Yes | `country_code`, `rule_type` (`fx_surrender`/`cash_incentive`/`import_tax`/`required_doc`/`compliance`), `code`, `name`, `rate`, `parameters` (JSON), `start_date`, `end_date`, `source_document`, `verified_by`, `is_active` | Index: `(company, country_code, rule_type, start_date)` |

### 3.4 `partners` (Parties, Banks, Screening)
All models inherit `CompanyScopedModel`.

| Model | Key Fields | Constraints / Notes |
|---|---|---|
| `Partner` | `partner_type` (`buyer`/`supplier`/`seller`/`shipper`/`cnf`), `name`, `country`, `tax_id`, `email`, `phone`, `bin_vat`, `erc_no`, `erc_date`, `irc_no`, `irc_date`, `cnf_registration_no`, `port`, `licence_expiry`, `notes`, `is_active` | Index: `(company, partner_type, name)` |
| `PartnerAddress` | `partner` (FK CASCADE), `kind` (`billing`/`shipping`/`registered`/`office`), `address_text`, `city`, `country`, `is_primary` | Ordered `-is_primary, kind` |
| `PartnerContact` | `partner` (FK CASCADE), `person`, `title`, `phone`, `email`, `is_primary` | Ordered `-is_primary, person` |
| `BankAccount` | `partner` (FK nullable), `bank_name`, `branch`, `account_no_encrypted`, `account_no_last4`, `swift_code` (8 or 11 char validator), `currency`, `is_default` | Account number Fernet-encrypted |
| `ScreeningResult` | `partner` (FK CASCADE), `match_score`, `decision` (`clear`/`review`/`blocked`), `reason`, `list_name`, `list_date`, `reviewed_by`, `reviewed_at` | Watchlist/compliance check history |

### 3.5 `catalog` (Products & Catalogues)
All models inherit `CompanyScopedModel`.

| Model | Key Fields | Constraints / Notes |
|---|---|---|
| `Product` | `sku`, `name`, `description`, `category`, `hs_code`, `hs_code_bd`, `unit`, `net_wt`, `gross_wt`, `cbm`, `cost`, `packing_cost`, `selling_price`, `currency`, `incentive_pct`, `avg_daily_use`, `lead_time_days`, `safety_stock`, `photo_key`, `is_active` | Unique `(company, sku)`; Check `cost >= 0`, `net_wt >= 0` |
| `Catalogue` | `partner` (FK nullable), `title`, `currency`, `notes`, `valid_until` | Customer-specific product catalogue |
| `CatalogueItem` | `catalogue` (FK CASCADE), `product`, `sku_snapshot`, `name_snapshot`, `hs_code_snapshot`, `unit_snapshot`, `moq`, `price`, `currency` | Stores master-data snapshots |
| `CatalogueSendLog` | `catalogue` (FK CASCADE), `recipients` (JSON), `subject`, `status` (`queued`/`sent`/`failed`), `error`, `sent_at` | Send audit history |

### 3.6 `sales` (Quotations, Proformas, Sales Orders)
All concrete models inherit `SalesDocumentBase` or `SalesLineBase` (both inherit `CompanyScopedModel`).

- **Abstract `SalesDocumentBase`**: `number`, `revision`, `status`, `buyer`, `buyer_name_snapshot`, `buyer_address_snapshot`, `date`, `currency`, `exchange_rate`, `incoterm`, `subtotal`, `discount`, `freight`, `insurance`, `other_charges`, `grand_total`, `amount_in_words`, `notes`, `rejection_reason`, `cancel_reason`, `approved_by`, `approved_at`.
- **Abstract `SalesLineBase`**: `product`, `sku_snapshot`, `name_snapshot`, `hs_code_snapshot`, `unit_snapshot`, `quantity`, `unit_price`, `line_amount`.

| Model | Extra Fields | Constraints / Notes |
|---|---|---|
| `Quotation` | `valid_until`, `parent` (self FK for revisions) | Unique `(company, number, revision)` |
| `QuotationLine` | `quotation` (FK CASCADE) | — |
| `Proforma` | `quotation` (FK nullable), `parent` (self FK), `port_of_loading`, `port_of_discharge`, `shipping_method`, `delivery_date`, `payment_terms`, `bank` (FK nullable → `partners.BankAccount`) | Unique `(company, number, revision)` |
| `ProformaLine` | `proforma` (FK CASCADE) | — |
| `SalesOrder` | `proforma` (FK nullable), `tender` (FK nullable → `tenders.Tender`), `port_of_loading`, `port_of_discharge`, `delivery_date`, `payment_terms`, `over_shipment_tolerance_pct` | Unique `(company, number, revision)` |
| `SalesOrderLine` | `sales_order` (FK CASCADE), `shipped_qty` | Property `remaining_qty = quantity - shipped_qty` |

### 3.7 `purchasing` (Offers, POs, Goods Receipts)
All models inherit `CompanyScopedModel`.

| Model | Key Fields | Constraints / Notes |
|---|---|---|
| `SupplierOffer` | `reference`, `supplier`, `supplier_name_snapshot`, `date`, `valid_until`, `currency`, `incoterm`, `lead_time_days`, `payment_terms`, `total_amount`, `selected`, `notes` | Supplier quote comparison |
| `SupplierOfferLine` | `offer` (FK CASCADE), `product`, `sku_snapshot`, `name_snapshot`, `quantity`, `unit_price`, `line_amount` | — |
| `PurchaseOrder` | `number`, `revision`, `status`, `supplier`, `supplier_name_snapshot`, `offer` (FK nullable), `date`, `expected_date`, `currency`, `exchange_rate`, `incoterm`, `payment_terms`, `subtotal`, `freight`, `insurance`, `grand_total`, `notes`, `approved_by`, `approved_at` | Unique `(company, number, revision)` |
| `PurchaseOrderLine` | `purchase_order` (FK CASCADE), `product`, `sku_snapshot`, `name_snapshot`, `hs_code_snapshot`, `unit_snapshot`, `quantity`, `received_qty`, `unit_price`, `line_amount` | Property `remaining_qty = quantity - received_qty` |
| `GoodsReceipt` | `number`, `purchase_order`, `warehouse` (FK → `inventory.Warehouse`), `receipt_date`, `status` (`draft`/`posted`), `notes` | Posting creates `StockMove` rows |
| `GoodsReceiptLine` | `receipt` (FK CASCADE), `po_line`, `lot_number`, `received_qty`, `shortage_qty`, `damage_qty`, `notes` | — |

### 3.8 `inventory` (Warehouses, Lots, Ledger, Tax, EUDR/CBAM)
All models inherit `CompanyScopedModel`.

| Model | Key Fields | Constraints / Notes |
|---|---|---|
| `Warehouse` | `code`, `name`, `location`, `is_active` | Unique `(company, code)` |
| `Lot` | `product`, `warehouse`, `lot_number`, `expiry_date`, `origin_country`, `unit_cost`, `cbam_emissions_per_unit` | Unique `(company, product, warehouse, lot_number)` |
| `StockMove` | `product`, `warehouse`, `lot` (nullable), `move_type` (12 types), `qty_delta` (signed), `unit_cost`, `total_value`, `reference_type`, `reference_id`, `reason`, `move_date` | **Immutable**. Index: `(company, product, warehouse, move_type)` |
| `StockReservation` | `product`, `warehouse`, `sales_order_line`, `quantity`, `is_active` | Links stock to SO lines |
| `StockCount` | `number`, `warehouse`, `count_date`, `status` (`draft`/`submitted`/`approved`/`posted`), `notes`, `approved_by`, `approved_at` | Physical count header |
| `StockCountLine` | `stock_count` (FK CASCADE), `product`, `lot` (nullable), `system_qty`, `counted_qty`, `variance_qty`, `reason` | Variance posts adjustments |
| `TaxRule` | `country_code`, `tax_type` (`customs_duty`/`excise`/`surtax`/`social_welfare`/`vat`/`withholding`), `hs_code_prefix`, `rate_pct`, `base_formula`, `is_recoverable`, `start_date`, `end_date`, `source_document`, `verified_by`, `notes`, `is_active` | Dated import tax rules |
| `TradeLot` | `lot` (1:1 CASCADE), `commodity`, `origin_region`, `eudr_compliant`, `cbam_installation`, `cbam_total_emissions_tco2`, `evidence_notes` | EUDR/CBAM compliance metadata |
| `PlotEvidence` | `trade_lot` (FK CASCADE), `producer_name`, `plot_reference`, `latitude`, `longitude`, `area_hectares`, `geojson` (JSON), `harvest_date`, `verified` | Farm plot geolocation evidence |

### 3.9 `shipping` (Shipments, Charges, Invoices, Packing Lists, CO)
All models inherit `CompanyScopedModel`.

| Model | Key Fields | Constraints / Notes |
|---|---|---|
| `CostCode` | `code`, `name`, `group` (10 groups), `split_method` (`value`/`weight`/`cbm`/`container`/`per_shipment`/`none`), `capitalize_to_stock`, `is_active` | Unique `(company, code)` |
| `FreightRate` | `mode` (`air`/`sea_lcl`/`sea_fcl`/`road`), `origin_port`, `destination_port`, `currency`, `rate_per_unit`, `minimum_charge`, `volumetric_divisor` (`6000.00`), `start_date`, `end_date` | Chargeable weight calculator input |
| `FreeTimeRule` | `carrier_or_port`, `charge_type` (`demurrage`/`detention`), `free_days`, `tiers` (JSON), `currency` | Tiered demurrage/detention rules |
| `Shipment` | `number`, `direction` (`export`/`import`), `sales_order`, `purchase_order`, `cnf_agent`, `mode`, `vessel_or_flight`, `voyage`, `port_of_loading`, `port_of_discharge`, `transit_corridor`, `bl_or_awb_number`, `single_window_ref`, `etd`, `eta`, `status` (7 statuses), `timeline` (JSON), `free_days`, `notes` | Unique `(company, number)` |
| `ShipmentContainer` | `shipment` (FK CASCADE), `container_no`, `seal_no`, `container_type` (`40HC`), `gross_weight_kg` | Container tracking |
| `ShipmentLine` | `shipment` (FK CASCADE), `order_line` (nullable), `product`, `quantity`, `cartons`, `net_weight_kg`, `gross_weight_kg`, `cbm` | Links shipped items to SO lines |
| `ShipmentCharge` | `shipment` (FK CASCADE), `cost_code`, `description`, `currency`, `estimated_amount`, `actual_amount`, `exchange_rate`, `in_stock_cost`, `approved`, `misc_reason` | Estimate vs actual charges |
| `CommercialInvoice` | `number`, `revision`, `status`, `shipment`, `buyer`, `buyer_name_snapshot`, `buyer_address_snapshot`, `lc` (nullable → `finance.LetterOfCredit`), `invoice_date`, `due_date`, `currency`, `exchange_rate`, `incoterm`, `subtotal`, `discount`, `freight`, `insurance`, `other_charges`, `grand_total`, `amount_in_words`, `issued_pdf_key`, `verification_code`, `notes`, `cancel_reason` | Unique `(company, number, revision)` |
| `CommercialInvoiceLine` | `invoice` (FK CASCADE), `order_line` (nullable), `product`, `*_snapshot`, `quantity`, `unit_price`, `line_amount` | Snapshot of product data |
| `PackingList` | `number`, `status`, `shipment`, `total_cartons`, `total_net_wt`, `total_gross_wt`, `total_cbm`, `shipping_marks` | Packing summary |
| `PackingListLine` | `packing_list` (FK CASCADE), `product`, `description_snapshot`, `carton_range`, `cartons`, `qty_per_carton`, `net_wt_per_carton`, `gross_wt_per_carton`, `cbm_per_carton`, `total_net_wt`, `total_gross_wt`, `total_cbm`, `marks` | Carton-level breakdown |
| `OriginCertificate` | `shipment`, `cert_type`, `issuing_body`, `certificate_number`, `issue_date`, `origin_country`, `destination_country`, `status`, `data_payload` (JSON) | Certificate of Origin |

### 3.10 `finance` (LCs, Payments, Cash Incentives)
All models inherit `CompanyScopedModel`.

| Model | Key Fields | Constraints / Notes |
|---|---|---|
| `LetterOfCredit` | `number`, `direction` (`export`/`import`), `partner`, `bank`, `proforma`, `amount`, `currency`, `issue_date`, `latest_ship_date`, `expiry_date`, `presentation_days` (`21`), `margin_amount`, `status`, `terms` | Unique `(company, number)` |
| `Payment` | `number`, `direction` (`inbound`/`outbound`), `partner`, `method`, `reference`, `amount`, `bank_charges`, `currency`, `exchange_rate`, `payment_date`, `status` (`draft`/`approved`), `export_type` (`goods`/`service`), `fx_surrendered_amount`, `fx_retained_amount`, `realised_fx_gain_loss`, `approved_by`, `approved_at`, `notes` | Maker-checker enforced in service layer |
| `PaymentAllocation` | `payment` (FK CASCADE), `invoice` (FK → `shipping.CommercialInvoice`), `amount`, `realised_fx_diff` | Invoice settlement split |
| `IncentiveClaim` | `invoice`, `sector`, `rate_pct`, `eligible_amount`, `claimed_amount`, `received_amount`, `claim_date`, `received_date`, `status`, `source_rule_ref` | Export cash incentive tracking |

### 3.11 `costing` (Export Cost Sheets & Import Landed Cost)
All models inherit `CompanyScopedModel`.

| Model | Key Fields | Constraints / Notes |
|---|---|---|
| `CostSheet` | `title`, `quotation` (nullable), `shipment` (nullable), `currency`, `sales_value`, `target_margin_pct`, `estimated_total_cost`, `actual_total_cost`, `estimated_profit`, `estimated_margin_pct`, `target_price`, `notes` | Estimate vs actual margin sheet |
| `CostSheetLine` | `cost_sheet` (FK CASCADE), `element_name`, `estimated_amount`, `actual_amount` | Cost line breakdown |
| `LandedCostAllocation` | `shipment` (nullable), `reference`, `currency`, `inputs` (JSON), `result` (JSON), `total_landed_cost` | Persisted allocation run |

### 3.12 `accounting` (GL, Periods, Journals, FX, Reconciliation)
All models inherit `CompanyScopedModel`.

| Model | Key Fields | Constraints / Notes |
|---|---|---|
| `Account` | `code`, `name`, `account_type` (`asset`/`liability`/`equity`/`income`/`cost_of_sales`/`expense`), `parent` (self FK), `currency`, `is_active` | Unique `(company, code)` |
| `FiscalPeriod` | `name`, `start_date`, `end_date`, `status` (`open`/`closed`), `closed_by`, `closed_at` | Locks posting when closed |
| `JournalEntry` | `number`, `entry_date`, `period`, `status` (`draft`/`posted`/`reversed`), `memo`, `source_type`, `source_id`, `source_event_key` (unique, nullable), `reversed_by_entry` (self FK), `posted_by`, `posted_at` | Posted entries cannot be deleted; permission `post_journalentry` |
| `JournalLine` | `entry` (FK CASCADE), `account`, `description`, `currency`, `exchange_rate`, `debit_local`, `credit_local`, `partner` (nullable), `shipment` (nullable), `cost_center` | Double-entry lines |
| `PostingRule` | `event_type`, `debit_account`, `credit_account`, `start_date`, `end_date`, `is_active` | Maps events to GL accounts |
| `ExchangeRate` | `currency`, `rate_date`, `rate_to_base`, `source` | Unique `(company, currency, rate_date)` |
| `BankStatementLine` | `bank_account` (nullable), `statement_date`, `amount`, `reference`, `description`, `matched_entry` (nullable), `reconciled` | Bank reconciliation |
| `TaxCode` | `code`, `name`, `rate_pct`, `start_date`, `end_date`, `source_document` | Unique `(company, code, start_date)` |
| `Budget` | `account`, `period`, `cost_center`, `amount` | Unique `(company, account, period, cost_center)` |

### 3.13 `tenders` (Bid Register & Checklist)
All models inherit `CompanyScopedModel`.

| Model | Key Fields | Constraints / Notes |
|---|---|---|
| `Tender` | `reference`, `title`, `issuer`, `buyer` (nullable), `closing_at`, `timezone_name`, `status` (`identified`/`preparing`/`submitted`/`won`/`lost`/`cancelled`), `go_no_go` (`pending`/`go`/`no_go`), `go_no_go_reason`, `estimated_value`, `currency`, `bid_security_amount`, `bid_security_bank`, `bid_security_expiry`, `bid_security_returned_date`, `notes` | Ordered by `closing_at` |
| `TenderTask` | `tender` (FK CASCADE), `title`, `owner` (nullable), `due_date`, `is_done` | Bid preparation checklist |

### 3.14 `automation` (Rules, Tasks, Assisted Extraction)
All models inherit `CompanyScopedModel`.

| Model | Key Fields | Constraints / Notes |
|---|---|---|
| `AutomationRule` | `name`, `trigger_event`, `action_type`, `config` (JSON), `is_enabled`, `requires_human_approval` | Per-company switches |
| `AutomationRun` | `rule` (FK CASCADE), `event_key`, `status` (`pending`/`succeeded`/`failed`), `error`, `output` (JSON) | Unique `(rule, event_key)` (idempotent) |
| `TaskTemplate` | `name`, `trigger_entity` (`sales_order`), `items` (JSON) | Reusable task checklists |
| `Task` | `title`, `description`, `object_type`, `object_id`, `owner` (nullable), `due_date`, `status` (`open`/`in_progress`/`done`/`escalated`) | Operational task tracker |
| `DocumentExtraction` | `attachment` (nullable), `doc_type`, `model_name`, `confidence`, `extracted_fields` (JSON), `status` (`suggested`/`confirmed`/`rejected`), `reviewer`, `reviewed_at` | Human-reviewed extraction only |

### 3.15 `core` and `reports`
Neither `core` nor `reports` defines concrete database tables (`core.CompanyScopedModel` is abstract, and `reports` aggregates live data from other apps).
