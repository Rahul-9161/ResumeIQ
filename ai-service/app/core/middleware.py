"""
ASGI middleware for enforcing streaming upload size limits.

Rejects requests that exceed MAX_UPLOAD_SIZE_MB before buffering the full payload
into memory. Checks the Content-Length header upfront when present, and monitors
streaming chunk sizes for chunked or unannounced payloads.
"""

import logging
from typing import Callable

from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class UploadTooLargeError(Exception):
    """Raised when an incoming request payload exceeds the maximum permitted byte size."""
    pass


class UploadSizeLimitMiddleware:
    """
    ASGI middleware that rejects oversized request bodies with HTTP 413.

    1. Upfront header check:
       Inspects Content-Length header. If present and > max_bytes, immediately
       returns HTTP 413 without reading the body chunks.

    2. Streaming chunk monitor:
       For requests with chunked transfer or missing/misreported Content-Length,
       tracks cumulative bytes received across `http.request` messages.
       If cumulative bytes exceed max_bytes, terminates receipt and returns HTTP 413.
    """

    def __init__(self, app: Callable, max_bytes: int):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # 1. Upfront Content-Length check
        content_length: int | None = None
        for name, value in scope.get("headers", []):
            if name.lower() == b"content-length":
                try:
                    content_length = int(value.decode("latin1"))
                except (ValueError, UnicodeDecodeError):
                    content_length = None
                break

        if content_length is not None and content_length > self.max_bytes:
            max_mb = self.max_bytes // (1024 * 1024)
            logger.warning(
                "Upload rejected upfront by Content-Length: %d bytes (limit: %d MB)",
                content_length,
                max_mb,
            )
            response = JSONResponse(
                status_code=413,
                content={
                    "type": "file_too_large",
                    "detail": (
                        f"Uploaded file exceeds the maximum allowed size of "
                        f"{max_mb} MB."
                    ),
                },
            )
            await response(scope, receive, send)
            return

        # 2. Streaming chunk tracker
        bytes_received = 0

        async def custom_receive() -> dict:
            nonlocal bytes_received
            message = await receive()
            if message["type"] == "http.request":
                bytes_received += len(message.get("body", b""))
                if bytes_received > self.max_bytes:
                    max_mb = self.max_bytes // (1024 * 1024)
                    logger.warning(
                        "Upload rejected mid-stream: cumulative %d bytes exceeded limit %d MB",
                        bytes_received,
                        max_mb,
                    )
                    raise UploadTooLargeError()
            return message

        try:
            await self.app(scope, custom_receive, send)
        except UploadTooLargeError:
            max_mb = self.max_bytes // (1024 * 1024)
            response = JSONResponse(
                status_code=413,
                content={
                    "type": "file_too_large",
                    "detail": (
                        f"Uploaded file exceeds the maximum allowed size of "
                        f"{max_mb} MB."
                    ),
                },
            )
            await response(scope, receive, send)
