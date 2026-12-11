"""
Unit tests for ModelManager thread-safety (Group A).

sentence_transformers and pydantic_settings are heavy packages that may not
be installed in the test environment. We stub all missing modules in
sys.modules before importing ModelManager so this file runs anywhere.

Tests cover:
- load() is idempotent (called twice → model loaded once)
- double-checked locking prevents duplicate loads under concurrency
- get() raises RuntimeError before load()
- get() returns the model after load()
- unload() resets state correctly
- is_loaded() reflects current state accurately
- Concurrent load() calls from many threads → model loaded exactly once
"""

import sys
import threading
import types
from unittest.mock import MagicMock, patch

import pytest

# ── Stub heavy / unavailable dependencies before importing app code ───────────

def _make_module(name: str, **attrs) -> types.ModuleType:
    mod = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    sys.modules[name] = mod
    return mod

from pydantic import BaseModel

# sentence_transformers
_make_module("sentence_transformers", SentenceTransformer=MagicMock)

# pydantic_settings — config.py needs BaseSettings and SettingsConfigDict
_make_module(
    "pydantic_settings",
    BaseSettings=BaseModel,
    SettingsConfigDict=dict,
)

# app.config — stub the settings singleton that model_manager reads
_fake_settings = MagicMock()
_fake_settings.MODEL_NAME = "all-MiniLM-L6-v2"
_fake_settings.LOG_LEVEL = "INFO"
_make_module("app.config", settings=_fake_settings)

# ── Now it is safe to import ModelManager ────────────────────────────────────
from app.core.model_manager import ModelManager  # noqa: E402  (stubs registered above)


@pytest.fixture(autouse=True)
def reset_model_manager():
    """Ensure ModelManager starts clean before every test."""
    ModelManager._model = None
    yield
    ModelManager._model = None


# ─── Basic lifecycle ──────────────────────────────────────────────────────────

class TestBasicLifecycle:

    @patch("app.core.model_manager.SentenceTransformer")
    def test_get_raises_before_load(self, _mock_st):
        with pytest.raises(RuntimeError, match="not loaded"):
            ModelManager.get()

    @patch("app.core.model_manager.SentenceTransformer")
    def test_is_loaded_false_before_load(self, _mock_st):
        assert ModelManager.is_loaded() is False

    @patch("app.core.model_manager.SentenceTransformer")
    def test_load_sets_model(self, mock_st):
        fake_model = MagicMock()
        fake_model.get_sentence_embedding_dimension.return_value = 384
        mock_st.return_value = fake_model

        ModelManager.load()

        assert ModelManager.is_loaded() is True
        assert ModelManager.get() is fake_model

    @patch("app.core.model_manager.SentenceTransformer")
    def test_get_returns_model_after_load(self, mock_st):
        fake_model = MagicMock()
        fake_model.get_sentence_embedding_dimension.return_value = 384
        mock_st.return_value = fake_model

        ModelManager.load()
        result = ModelManager.get()

        assert result is fake_model

    @patch("app.core.model_manager.SentenceTransformer")
    def test_unload_resets_state(self, mock_st):
        fake_model = MagicMock()
        fake_model.get_sentence_embedding_dimension.return_value = 384
        mock_st.return_value = fake_model

        ModelManager.load()
        assert ModelManager.is_loaded() is True

        ModelManager.unload()
        assert ModelManager.is_loaded() is False

    @patch("app.core.model_manager.SentenceTransformer")
    def test_get_raises_after_unload(self, mock_st):
        fake_model = MagicMock()
        fake_model.get_sentence_embedding_dimension.return_value = 384
        mock_st.return_value = fake_model

        ModelManager.load()
        ModelManager.unload()

        with pytest.raises(RuntimeError, match="not loaded"):
            ModelManager.get()


# ─── Idempotency ──────────────────────────────────────────────────────────────

class TestIdempotency:

    @patch("app.core.model_manager.SentenceTransformer")
    def test_load_twice_constructs_model_once(self, mock_st):
        """
        load() called twice must result in SentenceTransformer being
        instantiated exactly once — not twice.
        """
        fake_model = MagicMock()
        fake_model.get_sentence_embedding_dimension.return_value = 384
        mock_st.return_value = fake_model

        ModelManager.load()
        ModelManager.load()  # second call must be a no-op

        assert mock_st.call_count == 1

    @patch("app.core.model_manager.SentenceTransformer")
    def test_load_ten_times_constructs_once(self, mock_st):
        fake_model = MagicMock()
        fake_model.get_sentence_embedding_dimension.return_value = 384
        mock_st.return_value = fake_model

        for _ in range(10):
            ModelManager.load()

        assert mock_st.call_count == 1


# ─── Thread-safety ────────────────────────────────────────────────────────────

class TestThreadSafety:
    """
    Verify that concurrent load() calls from many threads result in
    SentenceTransformer being instantiated exactly once.

    Without double-checked locking, multiple threads can pass the first
    ``cls._model is None`` check before any of them assigns the model,
    causing N instantiations for N threads.
    """

    @patch("app.core.model_manager.SentenceTransformer")
    def test_concurrent_load_constructs_model_exactly_once(self, mock_st):
        fake_model = MagicMock()
        fake_model.get_sentence_embedding_dimension.return_value = 384
        mock_st.return_value = fake_model

        num_threads = 20
        barrier = threading.Barrier(num_threads)  # all threads start simultaneously
        errors: list[Exception] = []

        def load_in_thread():
            try:
                barrier.wait()  # synchronise thread start
                ModelManager.load()
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=load_in_thread) for _ in range(num_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors, f"Thread errors: {errors}"
        # Key assertion: despite 20 concurrent callers, model created only once
        assert mock_st.call_count == 1, (
            f"SentenceTransformer was instantiated {mock_st.call_count} times "
            f"instead of 1 — race condition detected."
        )

    @patch("app.core.model_manager.SentenceTransformer")
    def test_get_safe_during_concurrent_reads(self, mock_st):
        """
        get() must never return None or raise once the model is loaded,
        even when called from many threads simultaneously.
        """
        fake_model = MagicMock()
        fake_model.get_sentence_embedding_dimension.return_value = 384
        mock_st.return_value = fake_model

        ModelManager.load()

        num_threads = 50
        results: list = []
        errors: list[Exception] = []

        def read_model():
            try:
                results.append(ModelManager.get())
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=read_model) for _ in range(num_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors, f"Errors during concurrent get(): {errors}"
        assert len(results) == num_threads
        assert all(r is fake_model for r in results)
