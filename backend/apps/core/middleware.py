import time
import uuid
from .logging import set_request_id


class RequestIDMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        t0 = time.perf_counter()
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.request_id = req_id
        set_request_id(req_id)
        response = self.get_response(request)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        response["X-Request-ID"] = req_id
        response["X-Response-Time-Ms"] = f"{elapsed_ms:.2f}"
        return response


class CompanyContextMiddleware:
    """Attach request.company from the authenticated user's active membership (single JOIN query)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.company = None
        request.membership = None
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            from apps.accounts.models import Membership
            membership = (
                Membership.objects.select_related("company")
                .filter(user_id=user.pk, is_active=True)
                .first()
            )
            if membership is not None and membership.company_id:
                request.membership = membership
                request.company = membership.company
        return self.get_response(request)
