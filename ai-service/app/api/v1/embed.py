"""Embedding generation endpoint."""

import logging

from fastapi import APIRouter, HTTPException, Security, status

from app.core.executor import run_in_thread
from app.core.model_manager import ModelManager
from app.core.security import verify_api_key
from app.schemas.embed import EmbedRequest, EmbedResponse

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post(
    "/",
    response_model=EmbedResponse,
    summary="Generate text embeddings",
    description="Generates a 384-dimensional embedding vector for the given text.",
)
async def generate_embedding(
    request: EmbedRequest,
    _: str = Security(verify_api_key),
) -> EmbedResponse:
    """
    Generate a sentence embedding using the loaded transformer model.

    model.encode() is a synchronous, CPU/BLAS-bound call. It is offloaded
    to the shared ThreadPoolExecutor so it does not block the event loop.
    PyTorch releases the GIL during BLAS operations, so multiple concurrent
    encode() calls can run in parallel across threads.
    """
    model = ModelManager.get()
    if model is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Embedding model is not loaded. Service is starting up.",
        )

    def _encode() -> list[float]:
        embedding = model.encode(request.text, convert_to_tensor=False)
        return embedding.tolist()

    embedding_list: list[float] = await run_in_thread(_encode)

    logger.debug("Generated embedding: dimension=%d", len(embedding_list))
    return EmbedResponse(embedding=embedding_list, dimension=len(embedding_list))
