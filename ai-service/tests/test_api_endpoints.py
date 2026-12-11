"""
Integration tests for the FastAPI endpoints — file validation, error handling,
concurrency, streaming size enforcement, and CORS settings.

Uses FastAPI's TestClient (httpx-based, synchronous) so no real server is needed.

Stubs injected via sys.modules:
  - sentence_transformers  : ModelManager import chain
  - pydantic_settings      : config.py import chain
  - pdfplumber / PyPDF2    : pdf_extractor.py import chain
  - sklearn                : semantic_matcher import chain

The API key dependency (verify_api_key) is overridden via app.dependency_overrides
so we don't need a real key in tests.
"""

import io
import sys
import types
import zipfile
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Module stubs — must be inserted BEFORE any app import
# ---------------------------------------------------------------------------

def _make_module(name: str, **attrs):
    m = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(m, k, v)
    sys.modules[name] = m
    return m


from pydantic import BaseModel

# sentence_transformers
_make_module("sentence_transformers", SentenceTransformer=MagicMock)

# pydantic_settings — must NOT use setdefault; must override
_make_module("pydantic_settings", BaseSettings=BaseModel, SettingsConfigDict=dict)

# pdfplumber
_pdfplumber = _make_module("pdfplumber")
_pdfplumber.open = MagicMock()

# PyPDF2
_pypdf2 = _make_module("PyPDF2")
_pypdf2.PdfReader = MagicMock()

# scikit-learn / sklearn
_sklearn_metrics = _make_module("sklearn.metrics")
_sklearn_metrics_pairwise = _make_module("sklearn.metrics.pairwise")
_sklearn_metrics_pairwise.cosine_similarity = MagicMock(return_value=[[0.85]])
_make_module("sklearn", metrics=_sklearn_metrics)

# ---------------------------------------------------------------------------
# Now safe to import app modules
# ---------------------------------------------------------------------------

from fastapi import status
from fastapi.testclient import TestClient

from app.config import settings
from app.core.security import verify_api_key
from app.main import app

# Override API-key auth so test requests don't need a real key
app.dependency_overrides[verify_api_key] = lambda: "test-key"

client = TestClient(app, raise_server_exceptions=False)

# Convenience header; still required by routing even though the dep is overridden
HEADERS = {"X-API-Key": "test-key"}


# ---------------------------------------------------------------------------
# Helpers — minimal file bytes
# ---------------------------------------------------------------------------

def _pdf_bytes(text: str = "John Doe\njohn@example.com") -> bytes:
    return b"%PDF-1.4 " + text.encode()


def _docx_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", "<w:document/>")
    return buf.getvalue()


def _oversized_pdf_bytes() -> bytes:
    """Create a byte string just over MAX_UPLOAD_SIZE_MB."""
    limit = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    return b"%PDF-1.4 " + b"A" * (limit + 1)


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

class TestHealthCheck:
    def test_health_returns_ok(self):
        resp = client.get("/health")
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert data["status"] == "ok"
        assert "environment" in data


# ---------------------------------------------------------------------------
# File size validation & Streaming enforcement
# ---------------------------------------------------------------------------

class TestFileSizeValidation:
    def test_oversized_file_rejected_413(self):
        oversized = _oversized_pdf_bytes()
        resp = client.post(
            "/api/v1/parse/resume",
            headers=HEADERS,
            files={"file": ("resume.pdf", oversized, "application/pdf")},
        )
        assert resp.status_code == 413

    def test_oversized_response_has_detail(self):
        oversized = _oversized_pdf_bytes()
        resp = client.post(
            "/api/v1/parse/resume",
            headers=HEADERS,
            files={"file": ("resume.pdf", oversized, "application/pdf")},
        )
        body = resp.json()
        assert "detail" in body
        assert body.get("type") == "file_too_large"

    def test_within_size_limit_passes_size_check(self):
        """
        A small valid-magic PDF should NOT be rejected for size.
        It may still fail on text extraction (empty PDF), but that's a 422.
        """
        small_pdf = _pdf_bytes()
        with patch("app.api.v1.parse.PdfExtractor.extract", return_value=""):
            resp = client.post(
                "/api/v1/parse/resume",
                headers=HEADERS,
                files={"file": ("resume.pdf", small_pdf, "application/pdf")},
            )
        # 422 (empty text) is acceptable — means size validation passed
        assert resp.status_code != 413

    def test_streaming_middleware_upfront_header_rejection(self):
        """
        When Content-Length exceeds max limit, the middleware must reject immediately
        without ever reaching the route or reading the payload into memory.
        """
        oversized_length = str(settings.max_upload_size_bytes + 5000)
        custom_headers = {
            **HEADERS,
            "Content-Length": oversized_length,
            "Content-Type": "application/pdf",
        }
        # Send raw post with declared oversized Content-Length
        resp = client.post(
            "/api/v1/parse/resume",
            headers=custom_headers,
            content=b"%PDF-1.4 short dummy content",
        )
        assert resp.status_code == 413
        assert resp.json()["type"] == "file_too_large"

    @pytest.mark.asyncio
    async def test_streaming_chunk_rejection_without_content_length(self):
        """
        If Content-Length is missing or zero, streaming chunk monitor raises
        and rejects with 413 as soon as incoming chunks exceed max limit.
        """
        from app.core.middleware import UploadSizeLimitMiddleware

        scope = {
            "type": "http",
            "headers": [],  # no Content-Length
        }
        chunk = b"A" * 1024
        limit_bytes = 2048

        async def dummy_app(scope, receive, send):
            while True:
                msg = await receive()
                if not msg.get("more_body", False):
                    break

        middleware = UploadSizeLimitMiddleware(app=dummy_app, max_bytes=limit_bytes)

        # Sequence of streaming messages with more_body=True that together exceed limit_bytes
        messages = [
            {"type": "http.request", "body": chunk, "more_body": True},
            {"type": "http.request", "body": chunk, "more_body": True},
            {"type": "http.request", "body": chunk, "more_body": False},  # 3072 > 2048 -> triggers limit
        ]
        msg_iter = iter(messages)

        async def mock_receive():
            return next(msg_iter)

        response_captured = []

        async def mock_send(msg):
            response_captured.append(msg)

        await middleware(scope, mock_receive, mock_send)
        # Verify 413 HTTP status was sent
        assert any(
            msg.get("type") == "http.response.start" and msg.get("status") == 413
            for msg in response_captured
        )


# ---------------------------------------------------------------------------
# Magic-byte validation
# ---------------------------------------------------------------------------

class TestMagicByteValidation:
    def test_non_pdf_bytes_rejected_415(self):
        """A file with the wrong magic bytes must be rejected with 415."""
        fake_pdf = b"Not a real PDF file at all"
        resp = client.post(
            "/api/v1/parse/resume",
            headers=HEADERS,
            files={"file": ("resume.pdf", fake_pdf, "application/pdf")},
        )
        assert resp.status_code == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE

    def test_png_disguised_as_pdf_rejected(self):
        png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        resp = client.post(
            "/api/v1/parse/resume",
            headers=HEADERS,
            files={"file": ("resume.pdf", png_bytes, "application/pdf")},
        )
        assert resp.status_code == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE

    def test_exe_disguised_as_pdf_rejected(self):
        exe_bytes = b"MZ\x90\x00" + b"\x00" * 100
        resp = client.post(
            "/api/v1/parse/resume",
            headers=HEADERS,
            files={"file": ("cv.pdf", exe_bytes, "application/pdf")},
        )
        assert resp.status_code == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE

    def test_docx_file_rejected_as_unsupported(self):
        """DOCX uploads should be rejected (PDF-only endpoint)."""
        resp = client.post(
            "/api/v1/parse/resume",
            headers=HEADERS,
            files={"file": ("resume.docx", _docx_bytes(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert resp.status_code == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE

    def test_valid_pdf_magic_passes_magic_check(self):
        """PDF magic bytes should pass magic-byte validation (may hit 422 on empty text)."""
        with patch("app.api.v1.parse.PdfExtractor.extract", return_value=""):
            resp = client.post(
                "/api/v1/parse/resume",
                headers=HEADERS,
                files={"file": ("resume.pdf", _pdf_bytes(), "application/pdf")},
            )
        assert resp.status_code != status.HTTP_415_UNSUPPORTED_MEDIA_TYPE

    def test_415_response_has_detail(self):
        resp = client.post(
            "/api/v1/parse/resume",
            headers=HEADERS,
            files={"file": ("bad.pdf", b"JUNK", "application/pdf")},
        )
        assert "detail" in resp.json()


# ---------------------------------------------------------------------------
# Empty / unextractable PDF
# ---------------------------------------------------------------------------

class TestEmptyPdf:
    def test_empty_extracted_text_gives_422(self):
        with patch("app.api.v1.parse.PdfExtractor.extract", return_value=""):
            resp = client.post(
                "/api/v1/parse/resume",
                headers=HEADERS,
                files={"file": ("blank.pdf", _pdf_bytes(), "application/pdf")},
            )
        assert resp.status_code == 422

    def test_whitespace_only_text_gives_422(self):
        with patch("app.api.v1.parse.PdfExtractor.extract", return_value="   \n\t  "):
            resp = client.post(
                "/api/v1/parse/resume",
                headers=HEADERS,
                files={"file": ("blank.pdf", _pdf_bytes(), "application/pdf")},
            )
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Successful parse flow
# ---------------------------------------------------------------------------

class TestSuccessfulParse:
    def test_valid_pdf_returns_200(self):
        resume_text = (
            "John Doe\njohn@example.com\n\n"
            "SKILLS\nPython, Docker, AWS\n\n"
            "EXPERIENCE\nEngineer | Acme | 2021 - Present\n"
        )
        with patch("app.api.v1.parse.PdfExtractor.extract", return_value=resume_text):
            resp = client.post(
                "/api/v1/parse/resume",
                headers=HEADERS,
                files={"file": ("resume.pdf", _pdf_bytes(), "application/pdf")},
            )
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert "skills" in data
        assert "email" in data

    def test_job_parse_returns_200(self):
        jd = (
            "Requirements:\nPython, Docker, AWS\n\n"
            "Preferred:\nKubernetes, Terraform\n\n"
            "5+ years of experience. Full-time. Remote."
        )
        resp = client.post(
            "/api/v1/parse/job",
            headers=HEADERS,
            json={"text": jd},
        )
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert "required_skills" in data
        assert "preferred_skills" in data

    def test_job_parse_too_short_gives_422(self):
        """JobParseRequest has min_length=50 — short text must fail validation."""
        resp = client.post(
            "/api/v1/parse/job",
            headers=HEADERS,
            json={"text": "short"},
        )
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Global exception handler
# ---------------------------------------------------------------------------

class TestGlobalExceptionHandler:
    def test_validation_error_returns_422_json(self):
        """Sending a bad JSON body triggers the validation error handler."""
        resp = client.post(
            "/api/v1/parse/job",
            headers=HEADERS,
            json={"wrong_field": "value"},
        )
        assert resp.status_code == 422
        body = resp.json()
        assert "detail" in body
        assert body.get("type") == "validation_error"

    def test_validation_error_no_stack_trace(self):
        """The 422 response must not contain Python tracebacks."""
        resp = client.post(
            "/api/v1/parse/job",
            headers=HEADERS,
            json={},
        )
        body = resp.text
        assert "Traceback" not in body
        assert "File \"" not in body

    def test_unhandled_exception_returns_500(self):
        """An unexpected exception inside a handler must return 500, not expose traceback."""
        with patch(
            "app.api.v1.parse.JobParser.parse",
            side_effect=RuntimeError("unexpected internal error"),
        ):
            resp = client.post(
                "/api/v1/parse/job",
                headers=HEADERS,
                json={"text": "A" * 60},
            )
        assert resp.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        body = resp.json()
        assert "detail" in body
        assert "unexpected internal error" not in body  # internal detail not leaked
        assert "Traceback" not in resp.text


# ---------------------------------------------------------------------------
# CORS configuration
# ---------------------------------------------------------------------------

class TestCorsConfiguration:
    def test_allowed_origin_receives_cors_headers(self):
        origin = settings.allowed_origins_list[0]
        resp = client.options(
            "/health",
            headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
        )
        assert "access-control-allow-origin" in resp.headers

    def test_disallowed_origin_no_cors_header(self):
        resp = client.options(
            "/health",
            headers={
                "Origin": "http://evil.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
        allow_origin = resp.headers.get("access-control-allow-origin", "")
        assert allow_origin != "http://evil.example.com"

    def test_origins_list_non_empty(self):
        assert len(settings.allowed_origins_list) >= 1

    def test_origins_list_no_leading_trailing_space(self):
        for origin in settings.allowed_origins_list:
            assert origin == origin.strip()


# ---------------------------------------------------------------------------
# Concurrency — multiple simultaneous requests
# ---------------------------------------------------------------------------

class TestConcurrentRequests:
    """
    Verify that multiple simultaneous parse and analysis requests do not interfere.
    Uses a thread pool to fire requests in parallel against the TestClient.
    """

    def test_concurrent_job_parses(self):
        from concurrent.futures import ThreadPoolExecutor, as_completed

        jd = (
            "Requirements:\nPython, Docker, AWS, PostgreSQL\n"
            "5+ years of experience. Full-time. Remote."
        )
        n = 8

        def _post(_: int) -> int:
            return client.post(
                "/api/v1/parse/job",
                headers=HEADERS,
                json={"text": jd},
            ).status_code

        with ThreadPoolExecutor(max_workers=n) as pool:
            futures = [pool.submit(_post, i) for i in range(n)]
            statuses = [f.result() for f in as_completed(futures)]

        assert all(s == status.HTTP_200_OK for s in statuses), statuses

    def test_concurrent_file_validations(self):
        """Concurrent invalid file uploads must all get 415 — no cross-request contamination."""
        from concurrent.futures import ThreadPoolExecutor, as_completed

        n = 6

        def _post_bad(_: int) -> int:
            return client.post(
                "/api/v1/parse/resume",
                headers=HEADERS,
                files={"file": ("bad.pdf", b"JUNKJUNK", "application/pdf")},
            ).status_code

        with ThreadPoolExecutor(max_workers=n) as pool:
            futures = [pool.submit(_post_bad, i) for i in range(n)]
            statuses = [f.result() for f in as_completed(futures)]

        assert all(s == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE for s in statuses), statuses

    def test_concurrent_analyze_requests(self):
        """Concurrent calls to /api/v1/analyze/ should all succeed and return 200."""
        from concurrent.futures import ThreadPoolExecutor, as_completed

        payload = {
            "resume_text": "Experienced Python engineer with Docker, AWS, and PostgreSQL.",
            "job_text": "Looking for a Python engineer with AWS, Docker, and Kubernetes.",
            "resume_skills": ["Python", "Docker", "AWS", "PostgreSQL"],
            "job_required_skills": ["Python", "AWS", "Docker", "Kubernetes"],
        }
        n = 6

        with patch("app.services.semantic_matcher.SemanticMatcher.similarity", return_value=0.88):
            def _post_analyze(_: int) -> int:
                return client.post(
                    "/api/v1/analyze/",
                    headers=HEADERS,
                    json=payload,
                ).status_code

            with ThreadPoolExecutor(max_workers=n) as pool:
                futures = [pool.submit(_post_analyze, i) for i in range(n)]
                statuses = [f.result() for f in as_completed(futures)]

        assert all(s == status.HTTP_200_OK for s in statuses), statuses


# ---------------------------------------------------------------------------
# Additional edge cases: Security, Malformed requests, Authentication
# ---------------------------------------------------------------------------

class TestApiEdgeCasesExtended:
    def test_missing_api_key_returns_401(self):
        """When dependency override is removed, request without X-API-Key gets 401."""
        from app.core.security import verify_api_key

        # Temporarily clear override
        saved_override = app.dependency_overrides.pop(verify_api_key, None)
        try:
            resp = client.post(
                "/api/v1/parse/job",
                json={"text": "A" * 60},
                # Notice: no X-API-Key header sent
            )
            assert resp.status_code == status.HTTP_401_UNAUTHORIZED
            assert "detail" in resp.json()
        finally:
            if saved_override:
                app.dependency_overrides[verify_api_key] = saved_override

    def test_invalid_api_key_returns_401(self):
        """When invalid X-API-Key is passed, request gets 401."""
        from app.core.security import verify_api_key

        saved_override = app.dependency_overrides.pop(verify_api_key, None)
        try:
            resp = client.post(
                "/api/v1/parse/job",
                headers={"X-API-Key": "wrong-key-12345"},
                json={"text": "A" * 60},
            )
            assert resp.status_code == status.HTTP_401_UNAUTHORIZED
        finally:
            if saved_override:
                app.dependency_overrides[verify_api_key] = saved_override

    def test_analyze_missing_required_fields_returns_422(self):
        """Sending payload missing resume_text and job_text triggers 422."""
        resp = client.post(
            "/api/v1/analyze/",
            headers=HEADERS,
            json={"resume_skills": ["Python"]},
        )
        assert resp.status_code == 422

    def test_unsupported_file_format_plain_text_rejected_415(self):
        """Uploading plain text file returns 415 Unsupported Media Type."""
        resp = client.post(
            "/api/v1/parse/resume",
            headers=HEADERS,
            files={"file": ("resume.txt", b"Plain text resume contents", "text/plain")},
        )
        assert resp.status_code == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE

    def test_corrupted_pdf_with_valid_header_returns_422(self):
        """A PDF with valid %PDF header but unextractable corrupt content returns 422."""
        with patch("app.api.v1.parse.PdfExtractor.extract", return_value=""):
            resp = client.post(
                "/api/v1/parse/resume",
                headers=HEADERS,
                files={"file": ("corrupt.pdf", _pdf_bytes(), "application/pdf")},
            )
        assert resp.status_code == 422

    def test_embed_short_text_returns_422(self):
        """EmbedRequest requires min_length=1 — empty string returns 422."""
        resp = client.post(
            "/api/v1/embed/",
            headers=HEADERS,
            json={"text": ""},
        )
        assert resp.status_code == 422

    def test_empty_api_key_returns_401(self):
        from app.core.security import verify_api_key

        saved_override = app.dependency_overrides.pop(verify_api_key, None)
        try:
            resp = client.post(
                "/api/v1/parse/job",
                headers={"X-API-Key": ""},
                json={"text": "A" * 60},
            )
            assert resp.status_code == status.HTTP_401_UNAUTHORIZED
            assert settings.AI_SERVICE_API_KEY not in resp.text
        finally:
            if saved_override:
                app.dependency_overrides[verify_api_key] = saved_override

    def test_malformed_api_key_returns_401(self):
        from app.core.security import verify_api_key

        saved_override = app.dependency_overrides.pop(verify_api_key, None)
        try:
            resp = client.post(
                "/api/v1/parse/job",
                headers={"X-API-Key": f"Bearer {settings.AI_SERVICE_API_KEY}"},
                json={"text": "A" * 60},
            )
            assert resp.status_code == status.HTTP_401_UNAUTHORIZED
        finally:
            if saved_override:
                app.dependency_overrides[verify_api_key] = saved_override

    def test_empty_file_returns_400(self):
        resp = client.post(
            "/api/v1/parse/resume",
            headers=HEADERS,
            files={"file": ("empty.pdf", b"", "application/pdf")},
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert "empty" in resp.json()["detail"].lower()

    def test_unsupported_extension_with_pdf_magic_rejected_415(self):
        resp = client.post(
            "/api/v1/parse/resume",
            headers=HEADERS,
            files={"file": ("malware.exe", _pdf_bytes(), "application/pdf")},
        )
        assert resp.status_code == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE

    def test_wrong_mime_with_valid_pdf_accepted_200(self):
        resume_text = "John Doe\njohn@example.com\n\nSKILLS\nPython, Docker\n"
        with patch("app.api.v1.parse.PdfExtractor.extract", return_value=resume_text):
            resp = client.post(
                "/api/v1/parse/resume",
                headers=HEADERS,
                files={"file": ("resume.pdf", _pdf_bytes(), "text/plain")},
            )
        assert resp.status_code == status.HTTP_200_OK

    def test_extensionless_filename_valid_pdf_accepted_200(self):
        resume_text = "John Doe\njohn@example.com\n\nSKILLS\nPython, Docker\n"
        with patch("app.api.v1.parse.PdfExtractor.extract", return_value=resume_text):
            resp = client.post(
                "/api/v1/parse/resume",
                headers=HEADERS,
                files={"file": ("resume", _pdf_bytes(), "application/octet-stream")},
            )
        assert resp.status_code == status.HTTP_200_OK

    def test_malformed_json_syntax_returns_422_without_input_reflection(self):
        secret_marker = "SECRET_BODY_MARKER_123"
        resp = client.post(
            "/api/v1/parse/job",
            headers={**HEADERS, "Content-Type": "application/json"},
            content=f'{{"text": "{secret_marker}'.encode(),
        )
        assert resp.status_code == 422
        assert secret_marker not in resp.text
        assert "Traceback" not in resp.text

    def test_unhandled_exception_during_resume_parsing_returns_500(self):
        with (
            patch("app.api.v1.parse.PdfExtractor.extract", return_value="John Doe\nPython"),
            patch("app.api.v1.parse.ResumeParser.parse", side_effect=RuntimeError("SECRET_CRED=xyz")),
        ):
            resp = client.post(
                "/api/v1/parse/resume",
                headers=HEADERS,
                files={"file": ("resume.pdf", _pdf_bytes(), "application/pdf")},
            )
        assert resp.status_code == 500
        assert resp.json() == {
            "type": "internal_error",
            "detail": "An unexpected error occurred. Please try again later.",
        }
        assert "SECRET_CRED" not in resp.text

    def test_unhandled_exception_during_inference_returns_500(self):
        with patch(
            "app.services.semantic_matcher.SemanticMatcher.similarity",
            side_effect=RuntimeError("INTERNAL_MODEL_PATH=/srv/models"),
        ):
            resp = client.post(
                "/api/v1/analyze/",
                headers=HEADERS,
                json={
                    "resume_text": "Experienced Python FastAPI developer",
                    "job_text": "Looking for Python FastAPI developer",
                    "resume_skills": ["Python"],
                    "job_required_skills": ["Python"],
                },
            )
        assert resp.status_code == 500
        assert "INTERNAL_MODEL_PATH" not in resp.text
        assert "Traceback" not in resp.text


