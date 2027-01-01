from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from apps.accounts import views as account_views
from apps.accounts import employee_views
from apps.accounts import platform_views
from apps.accounts import super_admin_views
from apps.accounting import views as accounting_views
from apps.accounting import statements_views
from apps.audit import views as audit_views
from apps.automation import views as automation_views
from apps.automation import workflow_views
from apps.catalog import views as catalog_views
from apps.core import views as core_views
from apps.costing import views as costing_views
from apps.documents import views as doc_views
from apps.finance import views as finance_views
from apps.inventory import views as inv_views
from apps.partners import views as partner_views
from apps.purchasing import views as purchasing_views
from apps.purchasing import import_views
from apps.reports import views as report_views
from apps.sales import views as sales_views
from apps.sales import export_views
from apps.shipping import views as shipping_views
from apps.shipping import cargo_views
from apps.shipping import logistics_views
from apps.shipping import freight_views
from apps.tenders import views as tender_views

# No trailing slashes per repository convention
router = DefaultRouter(trailing_slash=False)

# Accounts & Audit & Documents
router.register("users", account_views.UserViewSet, basename="user")
router.register("invitations", account_views.InvitationViewSet, basename="invitation")
router.register("employees", employee_views.EmployeeViewSet, basename="employee")
router.register("custom-roles", employee_views.RoleViewSet, basename="custom-role")
router.register("company/branches", platform_views.CompanyBranchViewSet, basename="company-branch")
router.register("company/departments", platform_views.DepartmentViewSet, basename="company-department")
router.register("company/documents", platform_views.CompanyDocumentViewSet, basename="company-document")
router.register("platform/companies", platform_views.PlatformCompanyViewSet, basename="platform-company")
router.register("platform/registrations", platform_views.PlatformRegistrationViewSet, basename="platform-registration")
router.register("platform/plans", platform_views.SubscriptionPlanViewSet, basename="platform-plan")
router.register("platform/subscriptions", platform_views.CompanySubscriptionViewSet, basename="platform-subscription")
router.register("platform/modules", super_admin_views.PlatformModuleViewSet, basename="platform-module")
router.register("platform/support-tickets", super_admin_views.PlatformSupportTicketViewSet, basename="platform-support-ticket")
router.register("support-tickets", super_admin_views.CompanySupportTicketViewSet, basename="support-ticket")
router.register("platform/audit-logs", platform_views.PlatformAuditLogViewSet, basename="platform-audit-log")
router.register("audit-logs", audit_views.AuditLogViewSet, basename="audit-log")
router.register("notifications", audit_views.NotificationViewSet, basename="notification")
router.register("outbox-events", audit_views.OutboxEventViewSet, basename="outbox-event")
router.register("sequences", doc_views.SequenceViewSet, basename="sequence")
router.register("attachments", doc_views.AttachmentViewSet, basename="attachment")
router.register("country-rules", doc_views.CountryRuleViewSet, basename="country-rule")

# Partners & Catalog
router.register("partners", partner_views.PartnerViewSet, basename="partner")
router.register("bank-accounts", partner_views.BankAccountViewSet, basename="bank-account")
router.register("products", catalog_views.ProductViewSet, basename="product")
router.register("hs-codes", catalog_views.HSCodeViewSet, basename="hs-code")
router.register("catalogues", catalog_views.CatalogueViewSet, basename="catalogue")

# Sales & Purchasing
router.register("buyer-inquiries", export_views.BuyerInquiryViewSet, basename="buyer-inquiry")
router.register("quotations", sales_views.QuotationViewSet, basename="quotation")
router.register("proformas", sales_views.ProformaViewSet, basename="proforma")
router.register("sales-orders", sales_views.SalesOrderViewSet, basename="sales-order")
router.register("purchase-requests", purchasing_views.PurchaseRequestViewSet, basename="purchase-request")
router.register("rfqs", purchasing_views.SupplierRFQViewSet, basename="rfq")
router.register("supplier-offers", purchasing_views.SupplierOfferViewSet, basename="supplier-offer")
router.register("purchase-orders", purchasing_views.PurchaseOrderViewSet, basename="purchase-order")
router.register("receipts", purchasing_views.GoodsReceiptViewSet, basename="receipt")
router.register("import-requests", import_views.ImportRequestViewSet, basename="import-request")
router.register("customs-clearances", import_views.CustomsClearanceViewSet, basename="customs-clearance")

# Inventory & Shipping
router.register("warehouses", inv_views.WarehouseViewSet, basename="warehouse")
router.register("warehouse-locations", statements_views.WarehouseLocationViewSet, basename="warehouse-location")
router.register("lots", inv_views.LotViewSet, basename="lot")
router.register("stock-moves", inv_views.StockMoveViewSet, basename="stock-move")
router.register("stock-counts", inv_views.StockCountViewSet, basename="stock-count")
router.register("tax-rules", inv_views.TaxRuleViewSet, basename="tax-rule")
router.register("trade-lots", inv_views.TradeLotViewSet, basename="trade-lot")
router.register("plot-evidences", inv_views.PlotEvidenceViewSet, basename="plot-evidence")

router.register("cost-codes", shipping_views.CostCodeViewSet, basename="cost-code")
router.register("container-specs", cargo_views.ContainerSpecViewSet, basename="container-spec")
router.register("cargo-packages", cargo_views.CargoPackageViewSet, basename="cargo-package")
router.register("wagons", logistics_views.WagonSpecViewSet, basename="wagon")
router.register("vehicles", logistics_views.VehicleViewSet, basename="vehicle")
router.register("shipment-legs", logistics_views.ShipmentLegViewSet, basename="shipment-leg")
router.register("freight-rfqs", freight_views.FreightRFQViewSet, basename="freight-rfq")
router.register("freight-quotations", freight_views.FreightQuotationViewSet, basename="freight-quotation")
router.register("freight-rates", shipping_views.FreightRateViewSet, basename="freight-rate")
router.register("free-time-rules", shipping_views.FreeTimeRuleViewSet, basename="free-time-rule")
router.register("shipments", shipping_views.ShipmentViewSet, basename="shipment")
router.register("commercial-invoices", shipping_views.CommercialInvoiceViewSet, basename="commercial-invoice")
router.register("packing-lists", shipping_views.PackingListViewSet, basename="packing-list")
router.register("certificates", shipping_views.OriginCertificateViewSet, basename="certificate")

# Finance, Costing, Accounting
router.register("lcs", finance_views.LetterOfCreditViewSet, basename="lc")
router.register("payments", finance_views.PaymentViewSet, basename="payment")
router.register("incentive-claims", finance_views.IncentiveClaimViewSet, basename="incentive-claim")
router.register("cost-sheets", costing_views.CostSheetViewSet, basename="cost-sheet")
router.register("landed-costs", costing_views.LandedCostAllocationViewSet, basename="landed-cost")

router.register("accounts", accounting_views.AccountViewSet, basename="account")
router.register("periods", accounting_views.FiscalPeriodViewSet, basename="period")
router.register("journals", accounting_views.JournalEntryViewSet, basename="journal")
router.register("exchange-rates", accounting_views.ExchangeRateViewSet, basename="exchange-rate")
router.register("bank-reconciliation", accounting_views.BankStatementLineViewSet, basename="bank-reconciliation")
router.register("tax-codes", accounting_views.TaxCodeViewSet, basename="tax-code")
router.register("budgets", accounting_views.BudgetViewSet, basename="budget")

# Tenders & Automation
router.register("tenders", tender_views.TenderViewSet, basename="tender")
router.register("automation-rules", automation_views.AutomationRuleViewSet, basename="automation-rule")
router.register("workflows", workflow_views.WorkflowDefinitionViewSet, basename="workflow")
router.register("integrations", workflow_views.IntegrationConfigViewSet, basename="integration")
router.register("automation-runs", automation_views.AutomationRunViewSet, basename="automation-run")
router.register("task-templates", automation_views.TaskTemplateViewSet, basename="task-template")
router.register("tasks", automation_views.TaskViewSet, basename="task")
router.register("extractions", automation_views.DocumentExtractionViewSet, basename="extraction")

api_v1_patterns = [
    # Health & readiness
    path("health", core_views.health_view, name="health"),
    path("ready", core_views.ready_view, name="ready"),
    # Auth
    path("auth/csrf", account_views.csrf_view, name="auth-csrf"),
    path("auth/login", account_views.login_view, name="auth-login"),
    path("auth/logout", account_views.logout_view, name="auth-logout"),
    path("auth/password-reset", account_views.password_reset_request_view, name="auth-password-reset"),
    path("auth/password-reset/confirm", account_views.password_reset_confirm_view, name="auth-password-reset-confirm"),
    path("auth/2fa/setup", account_views.two_factor_setup_view, name="auth-2fa-setup"),
    path("auth/2fa/enable", account_views.two_factor_enable_view, name="auth-2fa-enable"),
    path("invitations/accept", account_views.invitation_accept_view, name="invitation-accept"),
    path("public/plans", platform_views.public_plans_view, name="public-plans"),
    path("company-registrations/apply", platform_views.company_registration_apply_view, name="company-registration-apply"),
    path("platform/dashboard", platform_views.platform_dashboard_view, name="platform-dashboard"),
    path("platform/system-health", platform_views.platform_system_health_view, name="platform-system-health"),
    path("platform/retry-failed-jobs", platform_views.platform_retry_failed_jobs_view, name="platform-retry-failed-jobs"),
    path("platform/settings", super_admin_views.platform_settings_view, name="platform-settings"),
    path("platform/security", super_admin_views.platform_security_view, name="platform-security"),
    path("platform/security/revoke-sessions", super_admin_views.platform_revoke_user_sessions_view, name="platform-revoke-sessions"),
    path("platform/reports/<str:name>", super_admin_views.platform_reports_view, name="platform-report"),
    path("company/dashboard", platform_views.company_dashboard_view, name="company-dashboard"),
    path("company/settings", platform_views.company_settings_view, name="company-settings"),
    path("imports/dashboard", import_views.import_dashboard_view, name="imports-dashboard"),
    path("exports/dashboard", export_views.export_dashboard_view, name="exports-dashboard"),
    path("sales-orders/<uuid:pk>/update-fulfillment", export_views.sales_order_fulfillment_view, name="so-update-fulfillment"),
    path("sales-orders/<uuid:pk>/reserve-stock", export_views.sales_order_reserve_stock_view, name="so-reserve-stock"),
    path("cargo/calculate-cbm", cargo_views.cargo_calculate_cbm_view, name="cargo-calculate-cbm"),
    path("cargo/estimate-containers", cargo_views.cargo_estimate_containers_view, name="cargo-estimate-containers"),
    path("cargo/allocate-cost", cargo_views.cargo_allocate_cost_view, name="cargo-allocate-cost"),
    path("logistics/air-chargeable-weight", logistics_views.air_chargeable_weight_view, name="logistics-air-cw"),
    path("logistics/rail-wagon-estimate", logistics_views.rail_wagon_estimate_view, name="logistics-rail-wagons"),
    path("logistics/road-cost", logistics_views.road_cost_view, name="logistics-road-cost"),
    path("shipments/<uuid:pk>/cost-variance", freight_views.shipment_cost_variance_view, name="shipment-cost-variance"),
    path("accounting/profit-and-loss", statements_views.profit_and_loss_view, name="accounting-pnl"),
    path("accounting/balance-sheet", statements_views.balance_sheet_view, name="accounting-bs"),
    path("costing/export-profitability", statements_views.export_profitability_view, name="export-profitability"),
    path("me", account_views.me_view, name="me"),
    path("company", account_views.company_view, name="company"),
    path("roles", account_views.roles_view, name="roles"),
    path("permissions", employee_views.permissions_catalog_view, name="permissions-catalog"),
    # Dashboard & reports
    path("dashboard", report_views.dashboard_view, name="dashboard"),
    path("dashboards/<str:role_key>", workflow_views.role_dashboard_view, name="role-dashboard"),
    path("search", report_views.global_search_view, name="global-search"),
    path("reports/<str:name>", report_views.report_view, name="report"),
    # OpenAPI schema
    path("schema", SpectacularAPIView.as_view(), name="schema"),
    path("docs", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    # Router
    path("", include(router.urls)),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1_patterns)),
]
