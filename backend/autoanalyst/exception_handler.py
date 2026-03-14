"""
Custom DRF exception handler.
Logs full errors server-side; returns clean messages to the client.
When DEBUG=True, returns full details for easier debugging.
"""

import logging
import traceback

from django.conf import settings
from rest_framework.views import exception_handler as drf_exception_handler
from rest_framework.response import Response
from rest_framework import status

logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    """
    Wraps DRF's default handler:
    - Known DRF exceptions → standard response (unchanged)
    - Unhandled exceptions → logged server-side, generic 500 to client
    - In DEBUG mode → full error details returned for easier debugging
    """
    # Let DRF handle its own exceptions first (400, 401, 403, 404, etc.)
    response = drf_exception_handler(exc, context)

    if response is not None:
        # DRF handled it — log and return as-is
        view = context.get("view", None)
        logger.warning(
            "DRF %s in %s: %s",
            response.status_code,
            view.__class__.__name__ if view else "unknown",
            exc,
        )
        return response

    # Unhandled exception — this would normally be a 500
    view = context.get("view", None)
    logger.error(
        "Unhandled exception in %s: %s\n%s",
        view.__class__.__name__ if view else "unknown",
        exc,
        traceback.format_exc(),
    )

    if settings.DEBUG:
        return Response(
            {
                "detail": str(exc),
                "type": type(exc).__name__,
                "traceback": traceback.format_exc().splitlines(),
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    return Response(
        {"detail": "An internal error occurred. Please try again later."},
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
