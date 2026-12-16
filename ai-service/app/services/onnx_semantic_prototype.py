"""
Minimal ONNX inference prototype for ``all-MiniLM-L6-v2``.

This module is an evaluation prototype and is intentionally decoupled from the
active PyTorch production pipeline (``app.core.model_manager`` and
``app.services.semantic_matcher`` remain unchanged).

Runtime inference in ``OnnxSemanticEmbedder`` depends ONLY on:
- ``onnxruntime``
- ``tokenizers``
- ``numpy``

Build-time conversion (``export_minilm_onnx``) uses the existing local
``SentenceTransformer`` weights once to produce ``model.onnx`` and
``tokenizer.json``.
"""

from __future__ import annotations

import logging
import os
import re
import shutil
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

logger = logging.getLogger(__name__)

DEFAULT_MAX_SEQ_LENGTH = 256
EMBEDDING_DIMENSION = 384


def _safe_cache_dirname(model_name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "--", model_name.strip())


def _default_onnx_cache_dir(model_name: str) -> Path:
    base = Path(os.environ.get("ONNX_CACHE_DIR") or (Path.home() / ".cache" / "resumeiq-onnx"))
    return base / _safe_cache_dirname(model_name)


def _mean_pool_and_normalize(
    token_embeddings: np.ndarray, attention_mask: np.ndarray
) -> np.ndarray:
    """Apply SentenceTransformer-compatible masked mean pooling and L2 normalization."""
    mask = np.expand_dims(attention_mask, axis=-1).astype(np.float32)
    summed = np.sum(token_embeddings.astype(np.float32) * mask, axis=1)
    counts = np.clip(np.sum(mask, axis=1), 1e-9, None)
    pooled = summed / counts
    norms = np.clip(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12, None)
    return (pooled / norms).astype(np.float32)


class OnnxSemanticEmbedder:
    """Pure ONNX Runtime embedder using ``all-MiniLM-L6-v2`` ONNX weights."""

    def __init__(
        self,
        model_path: str | Path,
        tokenizer_path: str | Path,
        max_seq_length: int = DEFAULT_MAX_SEQ_LENGTH,
    ) -> None:
        model_file = Path(model_path)
        tok_file = Path(tokenizer_path)
        if not model_file.is_file():
            raise FileNotFoundError(f"ONNX model file not found: {model_file}")
        if not tok_file.is_file():
            raise FileNotFoundError(f"Tokenizer file not found: {tok_file}")

        self.max_seq_length = max_seq_length
        self.tokenizer = Tokenizer.from_file(str(tok_file))
        self.tokenizer.enable_truncation(max_length=max_seq_length)
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")

        sess_options = ort.SessionOptions()
        sess_options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.session = ort.InferenceSession(
            str(model_file),
            sess_options=sess_options,
            providers=["CPUExecutionProvider"],
        )
        self._input_names = {inp.name for inp in self.session.get_inputs()}
        self._output_names = [out.name for out in self.session.get_outputs()]

    def get_sentence_embedding_dimension(self) -> int:
        return EMBEDDING_DIMENSION

    def encode(
        self,
        texts: str | list[str],
        convert_to_tensor: bool = False,
    ) -> np.ndarray:
        """
        Encode text or a list of texts into L2-normalized 384-d float32 vectors.

        ``convert_to_tensor`` is accepted for API compatibility with
        ``SentenceTransformer.encode``. Returns shape ``(384,)`` for a single
        string, or ``(N, 384)`` for a list.
        """
        if convert_to_tensor:
            raise ValueError("OnnxSemanticEmbedder only supports convert_to_tensor=False.")

        single_input = isinstance(texts, str)
        batch = [texts] if single_input else list(texts)
        if not batch:
            return np.empty((0, EMBEDDING_DIMENSION), dtype=np.float32)

        encodings = self.tokenizer.encode_batch(batch)
        feed = {
            "input_ids": np.asarray([e.ids for e in encodings], dtype=np.int64),
            "attention_mask": np.asarray([e.attention_mask for e in encodings], dtype=np.int64),
        }
        if "token_type_ids" in self._input_names:
            feed["token_type_ids"] = np.asarray([e.type_ids for e in encodings], dtype=np.int64)

        if "sentence_embedding" in self._output_names:
            outputs = self.session.run(["sentence_embedding"], feed)
            embeddings = np.asarray(outputs[0], dtype=np.float32)
        else:
            outputs = self.session.run([self._output_names[0]], feed)
            embeddings = _mean_pool_and_normalize(
                np.asarray(outputs[0], dtype=np.float32), feed["attention_mask"]
            )
        return embeddings[0] if single_input else embeddings

    def similarity(self, text_a: str, text_b: str) -> float:
        """Compute cosine similarity in ``[0.0, 1.0]`` matching ``SemanticMatcher``."""
        embeddings = self.encode([text_a, text_b])
        vec_a, vec_b = embeddings[0], embeddings[1]
        denom = float(np.linalg.norm(vec_a) * np.linalg.norm(vec_b))
        if denom == 0.0:
            return 0.0
        score = float(np.dot(vec_a, vec_b) / denom)
        return float(np.clip(score, 0.0, 1.0))


def resolve_onnx_artifacts(
    model_name: str = "all-MiniLM-L6-v2",
    onnx_dir: str | Path | None = None,
    local_files_only: bool = False,
) -> tuple[Path, Path]:
    """
    Locate or populate ``(model.onnx, tokenizer.json)`` for ``model_name``.

    Resolution order:
    1. Explicit ``onnx_dir`` if both files exist (or ``onnx/model.onnx`` inside it).
    2. Local persistent ONNX cache directory.
    3. Export from locally cached PyTorch SentenceTransformer weights if available.
    4. Download pre-exported ``onnx/model.onnx`` and ``tokenizer.json`` via
       ``huggingface_hub`` (requires zero PyTorch / Transformers dependencies).
    """
    if onnx_dir and str(onnx_dir).strip():
        explicit = Path(str(onnx_dir).strip())
        candidate_model = (
            explicit / "model.onnx"
            if (explicit / "model.onnx").is_file()
            else explicit / "onnx" / "model.onnx"
        )
        candidate_tok = explicit / "tokenizer.json"
        if candidate_model.is_file() and candidate_tok.is_file():
            return candidate_model, candidate_tok

    cache_dir = _default_onnx_cache_dir(model_name)
    cached_model = cache_dir / "model.onnx"
    cached_tok = cache_dir / "tokenizer.json"
    if cached_model.is_file() and cached_tok.is_file():
        return cached_model, cached_tok

    try:
        return export_minilm_onnx(cache_dir, model_name=model_name, local_files_only=True)
    except Exception:
        pass

    from huggingface_hub import hf_hub_download

    repo_id = f"sentence-transformers/{model_name}" if "/" not in model_name else model_name
    cache_dir.mkdir(parents=True, exist_ok=True)
    dl_model = Path(
        hf_hub_download(
            repo_id=repo_id,
            filename="onnx/model.onnx",
            local_files_only=local_files_only,
        )
    )
    dl_tok = Path(
        hf_hub_download(
            repo_id=repo_id,
            filename="tokenizer.json",
            local_files_only=local_files_only,
        )
    )
    shutil.copy2(dl_model, cached_model)
    shutil.copy2(dl_tok, cached_tok)
    return cached_model, cached_tok


def export_minilm_onnx(
    output_dir: str | Path,
    model_name: str = "all-MiniLM-L6-v2",
    local_files_only: bool = True,
) -> tuple[Path, Path]:
    """
    Export the cached SentenceTransformer model (transformer + mean pooling +
    L2 normalization) into ``model.onnx`` and copy ``tokenizer.json``.

    PyTorch and SentenceTransformers are imported lazily inside this helper so
    the runtime ``OnnxSemanticEmbedder`` carries zero PyTorch dependency.
    """
    import torch
    import torch.nn as nn
    import torch.nn.functional as F
    from huggingface_hub import snapshot_download
    from sentence_transformers import SentenceTransformer

    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    onnx_path = target_dir / "model.onnx"
    tokenizer_path = target_dir / "tokenizer.json"

    prev_offline = os.environ.get("HF_HUB_OFFLINE")
    if local_files_only:
        os.environ["HF_HUB_OFFLINE"] = "1"
    try:
        st_model = SentenceTransformer(model_name)
    finally:
        if prev_offline is None:
            os.environ.pop("HF_HUB_OFFLINE", None)
        else:
            os.environ["HF_HUB_OFFLINE"] = prev_offline

    snapshot_dir = Path(
        snapshot_download(
            f"sentence-transformers/{model_name}"
            if "/" not in model_name
            else model_name,
            local_files_only=local_files_only,
        )
    )
    shutil.copy2(snapshot_dir / "tokenizer.json", tokenizer_path)

    transformer = st_model[0].auto_model
    transformer.eval()

    class _SentenceOnnxWrapper(nn.Module):
        def __init__(self, backbone: nn.Module) -> None:
            super().__init__()
            self.backbone = backbone

        def forward(
            self,
            input_ids: torch.Tensor,
            attention_mask: torch.Tensor,
            token_type_ids: torch.Tensor,
        ) -> torch.Tensor:
            out = self.backbone(
                input_ids=input_ids,
                attention_mask=attention_mask,
                token_type_ids=token_type_ids,
            )
            token_embeddings = out.last_hidden_state
            mask = attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
            summed = torch.sum(token_embeddings * mask, dim=1)
            counts = torch.clamp(mask.sum(dim=1), min=1e-9)
            pooled = summed / counts
            return F.normalize(pooled, p=2, dim=1)

    wrapper = _SentenceOnnxWrapper(transformer)
    wrapper.eval()

    sample_ids = torch.ones((2, 16), dtype=torch.long)
    sample_mask = torch.ones((2, 16), dtype=torch.long)
    sample_types = torch.zeros((2, 16), dtype=torch.long)

    with torch.no_grad():
        torch.onnx.export(
            wrapper,
            (sample_ids, sample_mask, sample_types),
            str(onnx_path),
            export_params=True,
            opset_version=17,
            do_constant_folding=True,
            input_names=["input_ids", "attention_mask", "token_type_ids"],
            output_names=["sentence_embedding"],
            dynamic_axes={
                "input_ids": {0: "batch_size", 1: "sequence_length"},
                "attention_mask": {0: "batch_size", 1: "sequence_length"},
                "token_type_ids": {0: "batch_size", 1: "sequence_length"},
                "sentence_embedding": {0: "batch_size"},
            },
        )

    logger.info("Exported %s ONNX model to %s", model_name, onnx_path)
    return onnx_path, tokenizer_path
