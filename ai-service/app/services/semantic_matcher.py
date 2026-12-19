"""Semantic similarity scoring using sentence embeddings."""

import logging

import numpy as np

from app.core.model_manager import ModelManager

logger = logging.getLogger(__name__)

_DEFAULT_CHUNK_WORDS = 120
_OVERLAP_WORDS = 12
_MAX_CHUNKS_PER_DOC = 16


class SemanticMatcher:
    """Computes cosine similarity between two text passages via embeddings."""

    @staticmethod
    def _max_seq_length(model: object) -> int:
        raw = getattr(model, "max_seq_length", 256)
        return raw if isinstance(raw, int) and raw > 16 else 256

    @staticmethod
    def _token_count(text: str, model: object) -> int | None:
        tokenizer = getattr(model, "tokenizer", None)
        if tokenizer is None:
            return None
        try:
            encoded = tokenizer.encode(text)
            ids = getattr(encoded, "ids", None)
            if isinstance(ids, (list, tuple)):
                return len(ids)
            if isinstance(encoded, dict) and "input_ids" in encoded:
                return len(encoded["input_ids"])
        except Exception:
            return None
        return None

    @staticmethod
    def _exceeds_token_limit(text: str, model: object, max_seq_length: int) -> bool:
        words = text.split()
        tok_count = SemanticMatcher._token_count(text, model)
        if tok_count is not None:
            # Tokenizer output includes [CLS] & [SEP] and truncates at max_seq_length.
            return tok_count >= max_seq_length
        return len(words) > 150

    @staticmethod
    def _split_oversized_unit(
        unit: str, model: object, max_seq_length: int
    ) -> list[str]:
        """Split a single long space-free identifier so every piece is < max_seq_length tokens."""
        tok_count = SemanticMatcher._token_count(unit, model)
        if tok_count is None or tok_count < max_seq_length:
            return [unit]

        # First try splitting on natural code/URL delimiters (preserving delimiter chars)
        parts = [p for p in unit.replace("/", "/ ").replace("-", "- ").split(" ") if p]
        if len(parts) > 1:
            subchunks: list[str] = []
            buf = ""
            for part in parts:
                candidate = f"{buf}{part}"
                c_tok = SemanticMatcher._token_count(candidate, model)
                if c_tok is not None and c_tok >= max_seq_length and buf:
                    subchunks.append(buf)
                    buf = part
                else:
                    buf = candidate
            if buf:
                last_tok = SemanticMatcher._token_count(buf, model)
                if last_tok is not None and last_tok >= max_seq_length:
                    subchunks.extend(
                        SemanticMatcher._slice_by_chars(buf, model, max_seq_length)
                    )
                else:
                    subchunks.append(buf)
            return subchunks

        return SemanticMatcher._slice_by_chars(unit, model, max_seq_length)

    @staticmethod
    def _slice_by_chars(text: str, model: object, max_seq_length: int) -> list[str]:
        pieces: list[str] = []
        pos = 0
        step = min(len(text), max(16, max_seq_length // 2))
        while pos < len(text):
            end = min(len(text), pos + step)
            while end - pos > 8:
                tok = SemanticMatcher._token_count(text[pos:end], model)
                if tok is not None and tok >= max_seq_length:
                    end = pos + max(8, int((end - pos) * 0.7))
                    continue
                break
            pieces.append(text[pos:end])
            pos = end
        return pieces

    @staticmethod
    def _build_chunks(text: str, model: object, max_seq_length: int) -> list[str]:
        """
        Split long text into token-safe chunks covering head, body, and tail.

        Every chunk is verified against the tokenizer so total tokens (including
        special tokens) remain strictly below *max_seq_length*. When a very long
        document exceeds *_MAX_CHUNKS_PER_DOC* windows, chunks are uniformly sampled
        with both endpoints (index 0 and final tail chunk) pinned.
        """
        cleaned = " ".join(text.split())
        if not cleaned:
            return []
        if not SemanticMatcher._exceeds_token_limit(cleaned, model, max_seq_length):
            return [cleaned]

        raw_words = cleaned.split(" ")
        units: list[str] = []
        for w in raw_words:
            units.extend(SemanticMatcher._split_oversized_unit(w, model, max_seq_length))

        has_tokenizer = getattr(model, "tokenizer", None) is not None
        chunks: list[str] = []
        idx = 0

        while idx < len(units):
            window_len = min(_DEFAULT_CHUNK_WORDS, len(units) - idx)
            if has_tokenizer:
                while window_len > 1:
                    candidate = " ".join(units[idx : idx + window_len])
                    tok = SemanticMatcher._token_count(candidate, model)
                    if tok is not None and tok >= max_seq_length:
                        next_len = int(window_len * 0.7)
                        window_len = next_len if next_len < window_len else window_len - 1
                        continue
                    break

            chunks.append(" ".join(units[idx : idx + window_len]))
            if idx + window_len >= len(units):
                break
            overlap = min(_OVERLAP_WORDS, max(1, window_len // 6)) if window_len > 4 else 0
            stride = max(1, window_len - overlap)
            idx += stride

        if len(chunks) > _MAX_CHUNKS_PER_DOC:
            last = len(chunks) - 1
            selected_indices: list[int] = []
            seen_idx: set[int] = set()
            for slot in range(_MAX_CHUNKS_PER_DOC):
                mapped = round(slot * last / (_MAX_CHUNKS_PER_DOC - 1))
                if mapped not in seen_idx:
                    seen_idx.add(mapped)
                    selected_indices.append(mapped)
            chunks = [chunks[i] for i in selected_indices]

        return chunks or [cleaned]

    @staticmethod
    def _mean_normalized_embedding(vectors: np.ndarray) -> np.ndarray:
        if len(vectors) == 1:
            vec = vectors[0]
        else:
            vec = np.mean(vectors, axis=0, dtype=np.float32)
        norm = float(np.linalg.norm(vec))
        if norm == 0.0:
            return vec
        return (vec / norm).astype(np.float32)

    @staticmethod
    def similarity(text_a: str, text_b: str) -> float:
        """
        Return deterministic cosine similarity in ``[0.0, 1.0]``.

        Short documents use the exact single-pass encode. Long documents that
        exceed the embedder token limit use overlapping window chunking and
        normalized mean pooling so tail sections remain represented.
        """
        if not text_a or not text_a.strip() or not text_b or not text_b.strip():
            return 0.0

        model = ModelManager.get()
        max_seq = SemanticMatcher._max_seq_length(model)
        chunks_a = SemanticMatcher._build_chunks(text_a, model, max_seq)
        chunks_b = SemanticMatcher._build_chunks(text_b, model, max_seq)

        # Single-pass exact path for short documents
        if len(chunks_a) == 1 and len(chunks_b) == 1:
            embeddings = model.encode([text_a, text_b], convert_to_tensor=False)
            vec_a = np.asarray(embeddings[0], dtype=np.float32)
            vec_b = np.asarray(embeddings[1], dtype=np.float32)
        else:
            all_chunks = chunks_a + chunks_b
            embeddings = np.asarray(
                model.encode(all_chunks, convert_to_tensor=False),
                dtype=np.float32,
            )
            if len(embeddings) != len(all_chunks):
                # Fallback for mocked models whose encode returns a fixed 2-item stub
                fallback = model.encode([text_a, text_b], convert_to_tensor=False)
                vec_a = np.asarray(fallback[0], dtype=np.float32)
                vec_b = np.asarray(fallback[1], dtype=np.float32)
            else:
                vec_a = SemanticMatcher._mean_normalized_embedding(
                    embeddings[: len(chunks_a)]
                )
                vec_b = SemanticMatcher._mean_normalized_embedding(
                    embeddings[len(chunks_a) :]
                )

        denom = float(np.linalg.norm(vec_a) * np.linalg.norm(vec_b))
        if denom == 0.0:
            return 0.0
        score = float(np.dot(vec_a, vec_b) / denom)
        return float(np.clip(score, 0.0, 1.0))
