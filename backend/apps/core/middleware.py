import uuid
from .logging import set_request_id


class RequestIDMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.request_id = req_id
        set_request_id(req_id)
        response = self.get_response(request)
        response["X-Request-ID"] = req_id
        return response


class CompanyContextMiddleware:
    """Attach request.company from the authenticated user's active membership."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.company = None
        request.membership = None
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            membership = getattr(user, "membership", None)
            if membership is not None and membership.is_active and membership.company_id:
                request.membership = membership
                request.company = membership.company
        return self.get_response(request)
