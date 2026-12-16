# ══════════════════════════════════════════════
# ResumeIQ AI Service Dockerfile
# ══════════════════════════════════════════════
FROM python:3.11-slim AS base
WORKDIR /app

ENV HF_HOME=/app/.cache/huggingface \
    ONNX_CACHE_DIR=/app/.cache/resumeiq-onnx \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install slim ONNX production dependencies (no PyTorch)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy app + pre-cache ONNX model & tokenizer for non-root runtime user
COPY app/ ./app/
RUN addgroup --system app && adduser --system --ingroup app app && \
    mkdir -p /app/.cache/huggingface /app/.cache/resumeiq-onnx && \
    python -c "from app.services.onnx_semantic_prototype import resolve_onnx_artifacts; resolve_onnx_artifacts('all-MiniLM-L6-v2')" && \
    chown -R app:app /app/.cache /app/app

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=90s --retries=3 \
  CMD curl -fsS http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
