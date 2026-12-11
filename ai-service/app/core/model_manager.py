"""
Singleton manager for the sentence transformer model.
Loads once at startup and is reused across all requests.

Thread-safety design
--------------------
Problem
    Without synchronisation, two threads can both pass the ``cls._model is None``
    check in ``load()`` before either has assigned the model, causing two full
    model loads to race — one of which is wasted and the second silently
    overwrites the first.

Solution — double-checked locking
    1. First check (without the lock): fast path for the common case where
       the model is already loaded. No lock contention at all after startup.
    2. Acquire the lock only when ``_model`` might be None.
    3. Second check (inside the lock): guarantees only one thread proceeds
       with the actual load even if two threads passed the first check together.

Why not lock ``get()``?
    Python's GIL makes reading a single object reference (``cls._model``)
    atomic — no torn reads are possible. Locking ``get()`` on every inference
    request would create unnecessary contention without safety benefit.
    ``load()`` and ``unload()`` are called rarely (startup / shutdown), so
    locking them is cheap overall.

Thread vs process execution (advisory — applied in Group C)
    CPU-intensive operations (ML inference, PDF parsing) will be offloaded
    via ``asyncio.get_event_loop().run_in_executor(executor, fn)`` in Group C.

    ThreadPoolExecutor is preferred over ProcessPoolExecutor here because:
    - PyTorch / sentence-transformers release the GIL during BLAS/C++ matrix
      operations, so multiple threads achieve real concurrency for inference.
    - ProcessPoolExecutor requires pickling large tensors and duplicating the
      ~90 MB model in each worker process — prohibitive memory and latency cost.
    - ThreadPoolExecutor shares the already-loaded model across all threads
      with zero copy overhead.
"""

from __future__ import annotations
import logging
import threading
from typing import Optional

from sentence_transformers import SentenceTransformer

from app.config import settings

logger = logging.getLogger(__name__)


class ModelManager:
    """
    Thread-safe singleton that holds the loaded SentenceTransformer model.

    Public API
    ----------
    load()      — load the model (called once at startup from the lifespan hook)
    unload()    — release the model reference (called at shutdown)
    get()       — return the model; raises RuntimeError if not yet loaded
    is_loaded() — check without raising
    """

    _model: Optional[SentenceTransformer] = None
    # Protects the write path (load / unload) only.
    # get() and is_loaded() intentionally do NOT acquire this lock — see module docstring.
    _load_lock: threading.Lock = threading.Lock()

    @classmethod
    def load(cls) -> None:
        """
        Load the sentence transformer model into memory.

        Uses double-checked locking so concurrent callers during startup
        do not each trigger a full model load.
        """
        # --- First check (no lock — fast path) ---
        if cls._model is not None:
            return

        # --- Acquire lock only when model might still be None ---
        with cls._load_lock:
            # --- Second check (inside lock — prevents duplicate load) ---
            if cls._model is None:
                logger.info("Loading model '%s' ...", settings.MODEL_NAME)
                cls._model = SentenceTransformer(settings.MODEL_NAME)
                logger.info(
                    "Model '%s' loaded successfully (embedding dim: %d).",
                    settings.MODEL_NAME,
                    cls._model.get_sentence_embedding_dimension(),
                )

    @classmethod
    def unload(cls) -> None:
        """
        Release the model reference.

        On CPU this lets the garbage collector reclaim memory.
        Note: on GPU, call ``torch.cuda.empty_cache()`` separately if needed.
        """
        with cls._load_lock:
            cls._model = None
        logger.info("Model unloaded.")

    @classmethod
    def is_loaded(cls) -> bool:
        """Return True if the model is currently loaded. No lock required (atomic read)."""
        return cls._model is not None

    @classmethod
    def get(cls) -> SentenceTransformer:
        """
        Return the loaded model.

        Raises
        ------
        RuntimeError
            If called before ``load()`` has completed successfully.
        """
        # No lock — reading a single object reference is atomic under the GIL.
        model = cls._model
        if model is None:
            raise RuntimeError(
                "SentenceTransformer model is not loaded. "
                "Ensure ModelManager.load() completed successfully at startup."
            )
        return model
