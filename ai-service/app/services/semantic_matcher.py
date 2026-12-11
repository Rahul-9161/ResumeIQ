"""Semantic similarity scoring using sentence transformers."""

import logging
from sklearn.metrics.pairwise import cosine_similarity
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
        score = cosine_similarity([embeddings[0]], [embeddings[1]])[0][0]
        return float(np.clip(score, 0.0, 1.0))
