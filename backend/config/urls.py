from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from apps.accounts import views as account_views
from apps.accounting import views as accounting_views
from apps.audit import views as audit_views
from apps.automation import views as automation_views
from apps.catalog import views as catalog_views
from apps.core import views as core_views
from apps.costing import views as costing_views
from apps.documents import views as doc_views
from apps.finance import views as finance_views
from apps.inventory import views as inv_views
from apps.partners import views as partner_views
from apps.purchasing import views as purchasing_views
from apps.reports import views as report_views
from apps.sales import views as sales_views
from apps.shipping import views as shipping_views
from apps.tenders import views as tender_views

# No trailing slashes per repository convention
router = DefaultRouter(trailing_slash=False)

# Accounts & Audit & Documents
router.register("users", account_views.UserViewSet, basename="user")
router.register("invitations", account_views.InvitationViewSet, basename="invitation")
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
router.register("catalogues", catalog_views.CatalogueViewSet, basename="catalogue")

# Sales & Purchasing
router.register("quotations", sales_views.QuotationViewSet, basename="quotation")
router.register("proformas", sales_views.ProformaViewSet, basename="proforma")
router.register("sales-orders", sales_views.SalesOrderViewSet, basename="sales-order")
router.register("supplier-offers", purchasing_views.SupplierOfferViewSet, basename="supplier-offer")
router.register("purchase-orders", purchasing_views.PurchaseOrderViewSet, basename="purchase-order")
router.register("receipts", purchasing_views.GoodsReceiptViewSet, basename="receipt")

# Inventory & Shipping
router.register("warehouses", inv_views.WarehouseViewSet, basename="warehouse")
router.register("lots", inv_views.LotViewSet, basename="lot")
router.register("stock-moves", inv_views.StockMoveViewSet, basename="stock-move")
router.register("stock-counts", inv_views.StockCountViewSet, basename="stock-count")
router.register("tax-rules", inv_views.TaxRuleViewSet, basename="tax-rule")
router.register("trade-lots", inv_views.TradeLotViewSet, basename="trade-lot")
router.register("plot-evidences", inv_views.PlotEvidenceViewSet, basename="plot-evidence")

router.register("cost-codes", shipping_views.CostCodeViewSet, basename="cost-code")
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
    path("me", account_views.me_view, name="me"),
    path("company", account_views.company_view, name="company"),
    path("roles", account_views.roles_view, name="roles"),
    # Dashboard & reports
    path("dashboard", report_views.dashboard_view, name="dashboard"),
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
