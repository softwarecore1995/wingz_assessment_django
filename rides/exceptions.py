"""Consistent JSON errors for API evaluation / edge cases."""

import logging

from django.conf import settings
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)


def api_exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if response is not None:
        return response

    if isinstance(exc, Http404):
        return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)

    logger.exception("Unhandled exception in API view", exc_info=exc)

    if settings.DEBUG:
        return Response(
            {"detail": str(exc), "type": exc.__class__.__name__},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    return Response(
        {"detail": "An unexpected error occurred."},
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )


class BadQueryParameters(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Invalid query parameters."
