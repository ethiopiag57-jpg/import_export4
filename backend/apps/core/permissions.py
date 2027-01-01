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


def ensure_company_context(request, require_active: bool = True):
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
        if require_active and getattr(company, "status", "active") != "active":
            return None, None
        return company, membership
    return None, None


class IsPlatformSuperAdmin(BasePermission):
    """Only platform super admins (is_superuser=True)."""

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        return bool(user and user.is_authenticated and user.is_active and user.is_superuser)


class IsPlatformAdmin(BasePermission):
    """Platform super admins and platform support admins (is_staff=True or is_superuser=True)."""

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not (user and user.is_authenticated and user.is_active):
            return False
        if user.is_superuser:
            return True
        if user.is_staff and request.method in SAFE_METHODS:
            return True
        if user.is_staff and getattr(view, "allow_support_write", False):
            return True
        return False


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
        required_feature = getattr(view, "required_feature", None)
        if required_feature:
            from apps.accounts.services import has_feature_access
            if not has_feature_access(company, required_feature):
                self.message = f"Module '{required_feature}' is not enabled on your company's subscription plan."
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
        company, membership = ensure_company_context(request)
        return bool(company and membership and membership.role == ROLE_COMPANY_ADMIN)


def has_role(user, roles) -> bool:
    if not user or not user.is_authenticated:
        return False
    membership = getattr(user, "membership", None)
    if not membership or not membership.is_active:
        return False
    if membership.role == ROLE_COMPANY_ADMIN:
        return True
    return membership.role in roles


# ---------------------------------------------------------------------------
# Section 02: Dynamic Permission, Data Scope & Approval Limit Enforcement
# ---------------------------------------------------------------------------

SCOPE_RANK = {
    "own": 1,
    "assigned": 2,
    "warehouse": 3,
    "department": 4,
    "branch": 5,
    "company": 6,
}


def get_active_employee_roles(user):
    if not user or not user.is_authenticated:
        return []
    membership = getattr(user, "membership", None)
    if not membership or not membership.is_active:
        return []
    profile = getattr(membership, "employee_profile", None)
    if not profile or profile.employment_status in ("suspended", "terminated"):
        return []
    return list(profile.roles.filter(company=membership.company, is_active=True).prefetch_related("permissions"))


def user_has_permission(user, perm_code: str) -> bool:
    if not user or not user.is_authenticated or not user.is_active:
        return False
    membership = getattr(user, "membership", None)
    if not membership or not membership.is_active:
        return False
    if getattr(membership.company, "status", "active") != "active":
        return False
    if membership.role == ROLE_COMPANY_ADMIN:
        return True
    for role in get_active_employee_roles(user):
        if role.permissions.filter(code=perm_code).exists():
            return True
    return False


def user_data_scope(user) -> str:
    membership = getattr(user, "membership", None)
    if not membership or not membership.is_active:
        return "own"
    if membership.role == ROLE_COMPANY_ADMIN:
        return "company"
    best = "own"
    for role in get_active_employee_roles(user):
        if SCOPE_RANK.get(role.data_scope, 0) > SCOPE_RANK.get(best, 0):
            best = role.data_scope
    return best


def user_approval_limit(user):
    """Returns max Decimal approval limit across active roles, or None for unlimited."""
    membership = getattr(user, "membership", None)
    if not membership or not membership.is_active:
        return 0
    if membership.role == ROLE_COMPANY_ADMIN:
        return None
    roles = get_active_employee_roles(user)
    if not roles:
        return 0
    limits = [r.approval_limit for r in roles]
    if any(lim is None for lim in limits):
        return None
    return max(limits)


class HasDynamicPermission(BasePermission):
    """
    Enforces granular module.action permissions defined on dynamic Role models.
    Configure `required_permission = "import.view"` or `permission_map = {"GET": "import.view", "POST": "import.create"}` on the view.
    """

    def has_permission(self, request, view):
        company, membership = ensure_company_context(request)
        if not company or not membership:
            return False
        if membership.role == ROLE_COMPANY_ADMIN:
            return True
        perm_map = getattr(view, "permission_map", None)
        if isinstance(perm_map, dict):
            code = perm_map.get(getattr(view, "action", None)) or perm_map.get(request.method)
        else:
            code = getattr(view, "required_permission", None)
        if not code:
            return True
        return user_has_permission(request.user, code)
