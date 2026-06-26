"""
Custom exception handler for consistent error response format.
"""

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


def custom_exception_handler(exc: Exception, context: dict) -> Response | None:
    """
    Return a consistent JSON error envelope for all DRF exceptions.

    Format::

        {
            "success": false,
            "error": {
                "code": "validation_error",
                "message": "Human-readable summary",
                "details": <original DRF error data>
            }
        }
    """
    response = exception_handler(exc, context)

    if response is None:
        return None

    code_map = {
        status.HTTP_400_BAD_REQUEST: "bad_request",
        status.HTTP_401_UNAUTHORIZED: "unauthorized",
        status.HTTP_403_FORBIDDEN: "forbidden",
        status.HTTP_404_NOT_FOUND: "not_found",
        status.HTTP_405_METHOD_NOT_ALLOWED: "method_not_allowed",
        status.HTTP_409_CONFLICT: "conflict",
        status.HTTP_500_INTERNAL_SERVER_ERROR: "internal_server_error",
    }

    message_map = {
        status.HTTP_400_BAD_REQUEST: "The request could not be processed due to validation errors.",
        status.HTTP_401_UNAUTHORIZED: "Authentication credentials were not provided or are invalid.",
        status.HTTP_403_FORBIDDEN: "You do not have permission to perform this action.",
        status.HTTP_404_NOT_FOUND: "The requested resource was not found.",
        status.HTTP_405_METHOD_NOT_ALLOWED: "This HTTP method is not allowed for this endpoint.",
        status.HTTP_409_CONFLICT: "The request conflicts with the current state of the resource.",
        status.HTTP_500_INTERNAL_SERVER_ERROR: "An unexpected error occurred. Please try again later.",
    }

    code = code_map.get(response.status_code, "error")
    message = message_map.get(response.status_code, "An error occurred.")

    response.data = {
        "success": False,
        "error": {
            "code": code,
            "message": message,
            "details": response.data,
        },
    }

    return response
