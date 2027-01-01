from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError


class ConflictError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Record was modified by another user. Refresh and try again."
    default_code = "conflict"


class BusinessRuleError(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Business rule violation."
    default_code = "business_rule_error"


def custom_exception_handler(exc, context):
    if isinstance(exc, DjangoValidationError):
        if hasattr(exc, "message_dict"):
            exc = ValidationError(exc.message_dict)
        else:
            exc = ValidationError(exc.messages)
    elif isinstance(exc, DjangoPermissionDenied):
        return Response(
            {"code": "permission_denied", "message": str(exc) or "Permission denied.", "fields": {}},
            status=status.HTTP_403_FORBIDDEN,
        )
    elif isinstance(exc, IntegrityError):
        return Response(
            {
                "code": "integrity_error",
                "message": "Operation violates a database constraint (duplicate or record in use).",
                "fields": {},
            },
            status=status.HTTP_409_CONFLICT,
        )

    response = exception_handler(exc, context)
    if response is None:
        return None

    code = getattr(exc, "default_code", "error")
    message = "Request failed."
    fields = {}

    if response.status_code == status.HTTP_400_BAD_REQUEST:
        code = "validation_error" if isinstance(exc, ValidationError) else code
        message = "Check the fields below"
        if isinstance(response.data, dict):
            fields = {
                k: (v if isinstance(v, list) else [str(v)])
                for k, v in response.data.items()
                if k != "detail"
            }
            if "detail" in response.data:
                message = str(response.data["detail"])
            elif fields:
                first_val = next(iter(fields.values()))
                if first_val and isinstance(first_val[0], str):
                    message = first_val[0]
        elif isinstance(response.data, list):
            fields = {"non_field_errors": [str(item) for item in response.data]}
            if response.data:
                message = str(response.data[0])
    else:
        if isinstance(response.data, dict) and "detail" in response.data:
            message = str(response.data["detail"])
            if response.status_code == 404:
                code = "not_found"
            elif response.status_code == 403:
                code = "permission_denied"
            elif response.status_code == 401:
                code = "not_authenticated"
            elif response.status_code == 409:
                code = "conflict"
            elif response.status_code == 429:
                code = "rate_limited"
        elif isinstance(response.data, str):
            message = response.data

    response.data = {
        "code": code,
        "message": message,
        "fields": fields,
    }
    return response
