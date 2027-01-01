from rest_framework.permissions import SAFE_METHODS, BasePermission

ROLE_COMPANY_ADMIN = "company_admin"
ROLE_EXPORT_MANAGER = "export_manager"
ROLE_MERCHANDISER = "merchandiser"
ROLE_IMPORT_OFFICER = "import_officer"
ROLE_DOCUMENTATION_OFFICER = "documentation_officer"
ROLE_ACCOUNTS_OFFICER = "accounts_officer"
ROLE_TENDER_OFFICER = "tender_officer"
ROLE_VIEWER = "viewer"

ALL_ROLES = {
    ROLE_COMPANY_ADMIN,
    ROLE_EXPORT_MANAGER,
    ROLE_MERCHANDISER,
    ROLE_IMPORT_OFFICER,
    ROLE_DOCUMENTATION_OFFICER,
    ROLE_ACCOUNTS_OFFICER,
    ROLE_TENDER_OFFICER,
    ROLE_VIEWER,
}

APPROVER_ROLES = {ROLE_COMPANY_ADMIN, ROLE_EXPORT_MANAGER}
FINANCE_ROLES = {ROLE_COMPANY_ADMIN, ROLE_ACCOUNTS_OFFICER}
BANK_UNMASK_ROLES = {ROLE_COMPANY_ADMIN, ROLE_ACCOUNTS_OFFICER, ROLE_EXPORT_MANAGER}


def ensure_company_context(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return None, None
    membership = getattr(request, "membership", None) or getattr(user, "membership", None)
    company = getattr(request, "company", None)
    if membership and membership.is_active and membership.company_id:
        if company is None:
            company = membership.company
            request.company = company
            request.membership = membership
        return company, membership
    return None, None


class RolePermission(BasePermission):
    """
    Company-scoped role permission.
    Set `allowed_roles` for write operations and optionally `read_roles` on the view.
    Viewers always have read-only access unless `read_roles` restricts it.
    """

    def has_permission(self, request, view):
        company, membership = ensure_company_context(request)
        if not company or not membership:
            return False
        role = membership.role
        if role == ROLE_COMPANY_ADMIN:
            return True

        if request.method in SAFE_METHODS:
            read_roles = getattr(view, "read_roles", None)
            if read_roles is None:
                return True
            return role in read_roles

        if role == ROLE_VIEWER:
            return False

        allowed_roles = getattr(view, "allowed_roles", None)
        if allowed_roles is None:
            return True
        return role in allowed_roles


class IsCompanyAdmin(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        membership = getattr(request, "membership", None) or getattr(user, "membership", None)
        return bool(membership and membership.is_active and membership.role == ROLE_COMPANY_ADMIN)


def has_role(user, roles) -> bool:
    if not user or not user.is_authenticated:
        return False
    membership = getattr(user, "membership", None)
    if not membership or not membership.is_active:
        return False
    if membership.role == ROLE_COMPANY_ADMIN:
        return True
    return membership.role in roles
