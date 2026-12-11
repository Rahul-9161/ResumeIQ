"""Pydantic schemas for embedding endpoints."""

from pydantic import BaseModel, Field
from typing import List


class EmbedRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Text to embed")


class EmbedResponse(BaseModel):
    embedding: List[float]
    dimension: int
