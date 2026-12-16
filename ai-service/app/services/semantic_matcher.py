"""Semantic similarity scoring using sentence embeddings."""

import logging

import numpy as np

from app.core.model_manager import ModelManager

logger = logging.getLogger(__name__)


class SemanticMatcher:
    """Computes cosine similarity between two text passages via embeddings."""

    @staticmethod
    def similarity(text_a: str, text_b: str) -> float:
        """Returns a similarity score in [0.0, 1.0]."""
        model = ModelManager.get()
        embeddings = model.encode([text_a, text_b], convert_to_tensor=False)
        vec_a = np.asarray(embeddings[0], dtype=np.float32)
        vec_b = np.asarray(embeddings[1], dtype=np.float32)
        denom = float(np.linalg.norm(vec_a) * np.linalg.norm(vec_b))
        if denom == 0.0:
            return 0.0
        score = float(np.dot(vec_a, vec_b) / denom)
        return float(np.clip(score, 0.0, 1.0))
