"""
Tests for Settings validation and configuration handling.

Verifies:
- Default configuration values
- Log level validation
- Upload size bounds validation
- CORS origin parsing and whitespace stripping
"""

import sys
import types
import pytest
from pydantic import BaseModel

pyd = types.ModuleType("pydantic_settings")
pyd.BaseSettings = BaseModel
pyd.SettingsConfigDict = dict
sys.modules["pydantic_settings"] = pyd

# Remove cached app.config if any to reload with new BaseSettings
sys.modules.pop("app.config", None)

from app.config import Settings


class TestConfigValidation:
    def test_default_settings(self):
        s = Settings()
        assert s.AI_SERVICE_API_KEY == "internal-dev-key"
        assert s.MAX_UPLOAD_SIZE_MB == 10
        assert s.max_upload_size_bytes == 10 * 1024 * 1024
        assert "http://localhost:8080" in s.allowed_origins_list

    def test_valid_log_levels(self):
        for level in ["debug", "info", "warning", "error", "critical"]:
            s = Settings(LOG_LEVEL=level)
            assert s.LOG_LEVEL == level.upper()

    def test_invalid_log_level_raises(self):
        with pytest.raises(ValueError, match="Invalid LOG_LEVEL"):
            Settings(LOG_LEVEL="TRACE")

    def test_max_upload_size_too_small(self):
        with pytest.raises(ValueError, match="MAX_UPLOAD_SIZE_MB must be between 1 and 100"):
            Settings(MAX_UPLOAD_SIZE_MB=0)

    def test_max_upload_size_too_large(self):
        with pytest.raises(ValueError, match="MAX_UPLOAD_SIZE_MB must be between 1 and 100"):
            Settings(MAX_UPLOAD_SIZE_MB=101)

    def test_empty_allowed_origins_raises(self):
        with pytest.raises(ValueError, match="ALLOWED_ORIGINS cannot be empty"):
            Settings(ALLOWED_ORIGINS="   ")

    def test_allowed_origins_list_strips_whitespace(self):
        s = Settings(ALLOWED_ORIGINS="  http://a.com , http://b.com   ")
        assert s.allowed_origins_list == ["http://a.com", "http://b.com"]

    def test_production_rejects_weak_or_default_api_key(self):
        with pytest.raises(ValueError, match="AI_SERVICE_API_KEY"):
            Settings(ENVIRONMENT="production")

    def test_production_accepts_strong_api_key(self):
        s = Settings(
            ENVIRONMENT="production",
            AI_SERVICE_API_KEY="strong-production-secret-key-2026",
            ALLOWED_ORIGINS="http://backend:8080",
        )
        assert s.ENVIRONMENT == "production"

    def test_model_backend_validation(self):
        assert Settings().MODEL_BACKEND == "onnx"
        for backend in ("onnx", "pytorch", "auto", "ONNX"):
            assert Settings(MODEL_BACKEND=backend).MODEL_BACKEND == backend.lower()
        with pytest.raises(ValueError, match="Invalid MODEL_BACKEND"):
            Settings(MODEL_BACKEND="invalid-engine")
