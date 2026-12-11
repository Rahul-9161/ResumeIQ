from fastapi import APIRouter
from app.api.v1 import parse, embed, analyze

router = APIRouter()
router.include_router(parse.router, prefix="/parse", tags=["Parsing"])
router.include_router(embed.router, prefix="/embed", tags=["Embeddings"])
router.include_router(analyze.router, prefix="/analyze", tags=["Analysis"])
