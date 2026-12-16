"""
Prototype validation and PyTorch-vs-ONNX parity tests for ``all-MiniLM-L6-v2``.

NOTE on module isolation:
Existing mocked API test modules (e.g. ``test_analyze_full.py``,
``test_api_endpoints.py``, ``test_model_manager.py``) replace
``sentence_transformers`` and ``sklearn`` in ``sys.modules`` with synthetic
``MagicMock`` modules during pytest collection. The module fixture below
temporarily clears those non-file stubs so real PyTorch/SentenceTransformer
reference weights can execute, and restores ``sys.modules`` on teardown so
unrelated test modules remain unaffected.
"""

from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.services.onnx_semantic_prototype import (
    DEFAULT_MAX_SEQ_LENGTH,
    EMBEDDING_DIMENSION,
    OnnxSemanticEmbedder,
    export_minilm_onnx,
)

# Representative domain texts spanning strong match, partial match, mismatch,
# and >256-token resumes to exercise SentenceTransformer truncation parity.
SAMPLE_PAIRS = [
    (
        "strong_backend_match",
        (
            "Alex Mercer\nSenior Software Engineer\n"
            "Skills: Python, FastAPI, Java, Spring Boot, PostgreSQL, Docker, Kubernetes, "
            "AWS, Redis, Git, CI/CD, REST APIs, Microservices, SQL.\n"
            "Experience: Built high-throughput FastAPI and Spring Boot microservices "
            "backed by PostgreSQL and Docker on AWS ECS/EKS."
        ),
        (
            "We are seeking a Senior Backend Engineer experienced with Python, FastAPI, "
            "Java, Spring Boot, PostgreSQL, REST APIs, Docker, Kubernetes, AWS, and CI/CD "
            "to architect scalable distributed microservices."
        ),
    ),
    (
        "partial_java_match",
        (
            "Priya Nair\nBackend Developer\n"
            "Skills: Java 21, Spring Boot, Hibernate, PostgreSQL, Maven, JUnit 5, Git.\n"
            "Experience: Developed enterprise REST APIs and Flyway migrations for "
            "financial workflows."
        ),
        (
            "Senior Cloud Platform Engineer: Requires Python, FastAPI, Terraform, "
            "Kubernetes, Kafka, Go, and AWS networking alongside SQL databases."
        ),
    ),
    (
        "domain_mismatch",
        (
            "Jordan Lee\nRetail Store Manager & Merchandising Lead\n"
            "Managed daily retail floor operations, inventory replenishment, POS cash "
            "reconciliation, visual merchandising, and seasonal staff scheduling."
        ),
        (
            "Staff Machine Learning Systems Engineer: PyTorch, CUDA kernels, C++20, "
            "distributed NCCL training, Triton inference server, and Linux kernel tuning."
        ),
    ),
    (
        "long_resume_truncation",
        (
            "Elena Rostova — Principal Distributed Systems Architect.\n"
            + (
                "Led design of fault-tolerant PostgreSQL clusters, Kafka event streaming "
                "pipelines, Spring Boot security gateways, and FastAPI NLP inference services "
                "across multi-region cloud environments. "
            )
            * 18
        ),
        (
            "Principal Software Architect to lead PostgreSQL data platforms, Kafka "
            "streaming, Spring Boot APIs, and Python ML microservices."
        ),
    ),
]


def _build_valid_pdf_bytes(lines: list[str]) -> bytes:
    """Create a minimal valid text-layer PDF parseable by pdfplumber / PyPDF2."""
    text_ops = ["BT", "/F1 11 Tf", "50 760 Td", "14 TL"]
    for line in lines:
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        text_ops.append(f"({escaped}) Tj T*")
    text_ops.append("ET")
    stream = "\n".join(text_ops).encode("latin-1")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin-1")
        + stream
        + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return bytes(out)


def _pop_stub_modules(prefixes: tuple[str, ...]) -> dict[str, object]:
    """Remove synthetic mock modules lacking ``__file__`` and return them for restore."""
    saved: dict[str, object] = {}
    for name in list(sys.modules):
        if name == "app.config" or any(name == p or name.startswith(f"{p}.") for p in prefixes):
            mod = sys.modules[name]
            if not getattr(mod, "__file__", None):
                saved[name] = sys.modules.pop(name)
    return saved


@pytest.fixture(scope="module")
def onnx_and_pytorch_refs(tmp_path_factory: pytest.TempPathFactory):
    """Export ``all-MiniLM-L6-v2`` once to a temp dir and load both engines."""
    stub_prefixes = (
        "sentence_transformers",
        "sklearn",
        "pydantic_settings",
        "pdfplumber",
        "PyPDF2",
    )
    saved_stubs = _pop_stub_modules(stub_prefixes)
    prev_offline = os.environ.get("HF_HUB_OFFLINE")
    os.environ["HF_HUB_OFFLINE"] = "1"

    try:
        import pdfplumber
        import PyPDF2
        from sentence_transformers import SentenceTransformer

        export_dir = tmp_path_factory.mktemp("minilm_onnx")
        onnx_path, tokenizer_path = export_minilm_onnx(export_dir, local_files_only=True)
        onnx_embedder = OnnxSemanticEmbedder(
            model_path=onnx_path,
            tokenizer_path=tokenizer_path,
            max_seq_length=DEFAULT_MAX_SEQ_LENGTH,
        )
        pytorch_model = SentenceTransformer("all-MiniLM-L6-v2")
        yield {
            "onnx": onnx_embedder,
            "pytorch": pytorch_model,
            "st_cls": SentenceTransformer,
            "pdfplumber": pdfplumber,
            "PyPDF2": PyPDF2,
            "onnx_path": onnx_path,
            "tokenizer_path": tokenizer_path,
            "export_dir": export_dir,
        }
    finally:
        if prev_offline is None:
            os.environ.pop("HF_HUB_OFFLINE", None)
        else:
            os.environ["HF_HUB_OFFLINE"] = prev_offline
        # Restore stub modules cleanly if prior tests had inserted them
        for name, mod in saved_stubs.items():
            sys.modules[name] = mod  # type: ignore[assignment]
        if "app.config" not in sys.modules:
            importlib.import_module("app.config")


class TestOnnxPrototypeUnit:

    def test_exported_artifacts_exist(self, onnx_and_pytorch_refs):
        onnx_path: Path = onnx_and_pytorch_refs["onnx_path"]
        tok_path: Path = onnx_and_pytorch_refs["tokenizer_path"]
        assert onnx_path.is_file()
        assert tok_path.is_file()
        assert onnx_path.stat().st_size > 50 * 1024 * 1024

    def test_missing_artifact_raises_file_not_found(self, tmp_path: Path):
        with pytest.raises(FileNotFoundError):
            OnnxSemanticEmbedder(tmp_path / "missing.onnx", tmp_path / "tokenizer.json")

    def test_single_and_batch_embedding_shapes_and_norms(self, onnx_and_pytorch_refs):
        embedder: OnnxSemanticEmbedder = onnx_and_pytorch_refs["onnx"]

        single = embedder.encode("Python FastAPI PostgreSQL Docker engineer")
        assert single.shape == (EMBEDDING_DIMENSION,)
        assert np.isclose(np.linalg.norm(single), 1.0, atol=1e-5)

        batch = embedder.encode(["Java Spring Boot", "Python FastAPI"])
        assert batch.shape == (2, EMBEDDING_DIMENSION)
        assert np.allclose(np.linalg.norm(batch, axis=1), 1.0, atol=1e-5)

    def test_empty_batch_returns_empty_matrix(self, onnx_and_pytorch_refs):
        embedder: OnnxSemanticEmbedder = onnx_and_pytorch_refs["onnx"]
        empty = embedder.encode([])
        assert empty.shape == (0, EMBEDDING_DIMENSION)

    def test_deterministic_repeated_inference(self, onnx_and_pytorch_refs):
        embedder: OnnxSemanticEmbedder = onnx_and_pytorch_refs["onnx"]
        text = "Senior Java Developer with Spring Boot, Hibernate, and PostgreSQL."
        vec1 = embedder.encode(text)
        vec2 = embedder.encode(text)
        assert np.allclose(vec1, vec2, atol=1e-6)


class TestPyTorchVsOnnxParity:

    @pytest.mark.parametrize("pair_name,resume_text,job_text", SAMPLE_PAIRS)
    def test_embedding_dimensions_and_numerical_parity(
        self, onnx_and_pytorch_refs, pair_name: str, resume_text: str, job_text: str
    ):
        onnx_embedder: OnnxSemanticEmbedder = onnx_and_pytorch_refs["onnx"]
        pt_model = onnx_and_pytorch_refs["pytorch"]

        pt_embs = np.asarray(
            pt_model.encode([resume_text, job_text], convert_to_tensor=False),
            dtype=np.float32,
        )
        onnx_embs = onnx_embedder.encode([resume_text, job_text])

        assert pt_embs.shape == (2, EMBEDDING_DIMENSION), pair_name
        assert onnx_embs.shape == (2, EMBEDDING_DIMENSION), pair_name

        max_abs_diff = float(np.max(np.abs(pt_embs - onnx_embs)))
        assert max_abs_diff < 1e-4, f"{pair_name}: max_abs_diff={max_abs_diff}"

        for idx in range(2):
            vec_cos = float(np.dot(pt_embs[idx], onnx_embs[idx]))
            assert vec_cos > 0.99999, f"{pair_name}[{idx}]: vec_cos={vec_cos}"

    @pytest.mark.parametrize("pair_name,resume_text,job_text", SAMPLE_PAIRS)
    def test_cosine_similarity_and_ats_score_parity(
        self, onnx_and_pytorch_refs, pair_name: str, resume_text: str, job_text: str
    ):
        onnx_embedder: OnnxSemanticEmbedder = onnx_and_pytorch_refs["onnx"]
        pt_model = onnx_and_pytorch_refs["pytorch"]

        pt_embs = np.asarray(
            pt_model.encode([resume_text, job_text], convert_to_tensor=False),
            dtype=np.float32,
        )
        pt_sim = float(
            np.clip(
                np.dot(pt_embs[0], pt_embs[1])
                / (np.linalg.norm(pt_embs[0]) * np.linalg.norm(pt_embs[1])),
                0.0,
                1.0,
            )
        )
        onnx_sim = onnx_embedder.similarity(resume_text, job_text)

        diff = abs(pt_sim - onnx_sim)
        assert diff < 1e-4, f"{pair_name}: pt={pt_sim:.6f} onnx={onnx_sim:.6f} diff={diff}"

        # Verify ATS pipeline semantic score formatting (0-100 scale rounded to 2 decimals)
        assert round(pt_sim * 100, 2) == pytest.approx(round(onnx_sim * 100, 2), abs=0.01)

    def test_relative_ranking_matches_baseline(self, onnx_and_pytorch_refs):
        onnx_embedder: OnnxSemanticEmbedder = onnx_and_pytorch_refs["onnx"]
        strong = SAMPLE_PAIRS[0]
        partial = SAMPLE_PAIRS[1]
        mismatch = SAMPLE_PAIRS[2]

        s_strong = onnx_embedder.similarity(strong[1], strong[2])
        s_partial = onnx_embedder.similarity(partial[1], partial[2])
        s_mismatch = onnx_embedder.similarity(mismatch[1], mismatch[2])

        assert s_strong > s_partial > s_mismatch


class TestOnnxPhase2Integration:
    """Real ModelManager, SemanticMatcher, /embed/, and /analyze/full integration tests."""

    def test_model_manager_and_semantic_matcher_onnx_vs_pytorch_fallback(
        self, onnx_and_pytorch_refs, monkeypatch: pytest.MonkeyPatch
    ):
        import app.core.model_manager as mm_mod
        from app.services.semantic_matcher import SemanticMatcher

        ModelManager = mm_mod.ModelManager
        export_dir = str(onnx_and_pytorch_refs["export_dir"])

        _, resume_text, job_text = SAMPLE_PAIRS[0]

        try:
            monkeypatch.setattr(mm_mod, "SentenceTransformer", onnx_and_pytorch_refs["st_cls"])
            monkeypatch.setattr(mm_mod.settings, "MODEL_BACKEND", "onnx", raising=False)
            monkeypatch.setattr(mm_mod.settings, "ONNX_MODEL_DIR", export_dir, raising=False)
            ModelManager.unload()
            ModelManager.load()
            assert ModelManager.active_backend() == "onnx"
            assert isinstance(ModelManager.get(), OnnxSemanticEmbedder)
            assert ModelManager.get().get_sentence_embedding_dimension() == EMBEDDING_DIMENSION
            onnx_score = SemanticMatcher.similarity(resume_text, job_text)

            # Verify fallback to PyTorch when backend="pytorch"
            monkeypatch.setattr(mm_mod.settings, "MODEL_BACKEND", "pytorch", raising=False)
            ModelManager.unload()
            ModelManager.load()
            assert ModelManager.active_backend() == "pytorch"
            pt_score = SemanticMatcher.similarity(resume_text, job_text)

            assert abs(onnx_score - pt_score) < 1e-4

            # Verify automatic fallback from failed ONNX load to PyTorch
            monkeypatch.setattr(mm_mod.settings, "MODEL_BACKEND", "onnx", raising=False)
            monkeypatch.setattr(
                ModelManager,
                "_load_onnx",
                classmethod(lambda cls: (_ for _ in ()).throw(RuntimeError("simulated onnx error"))),
            )
            ModelManager.unload()
            ModelManager.load()
            assert ModelManager.active_backend() == "pytorch"
        finally:
            ModelManager.unload()

    def test_embed_and_analyze_full_endpoints_live_with_onnx(
        self, onnx_and_pytorch_refs, monkeypatch: pytest.MonkeyPatch
    ):
        import app.core.model_manager as mm_mod
        import app.main as main_mod
        import app.services.pdf_extractor as pdf_ext_mod
        from app.core.security import verify_api_key

        ModelManager = mm_mod.ModelManager
        export_dir = str(onnx_and_pytorch_refs["export_dir"])
        pt_model = onnx_and_pytorch_refs["pytorch"]

        monkeypatch.setattr(mm_mod, "SentenceTransformer", onnx_and_pytorch_refs["st_cls"])
        monkeypatch.setattr(pdf_ext_mod, "pdfplumber", onnx_and_pytorch_refs["pdfplumber"])
        monkeypatch.setattr(pdf_ext_mod, "PyPDF2", onnx_and_pytorch_refs["PyPDF2"])
        monkeypatch.setattr(mm_mod.settings, "MODEL_BACKEND", "onnx", raising=False)
        monkeypatch.setattr(mm_mod.settings, "ONNX_MODEL_DIR", export_dir, raising=False)
        monkeypatch.setattr(main_mod.settings, "MODEL_BACKEND", "onnx", raising=False)
        monkeypatch.setattr(main_mod.settings, "ONNX_MODEL_DIR", export_dir, raising=False)
        main_mod.app.dependency_overrides[verify_api_key] = lambda: "test-key"

        try:
            with TestClient(main_mod.app) as live_client:
                assert ModelManager.active_backend() == "onnx"

                # 1. /api/v1/embed/ live ONNX verification
                sample_text = "Senior Backend Engineer skilled in Python, FastAPI, PostgreSQL, and Docker."
                embed_resp = live_client.post(
                    "/api/v1/embed/",
                    headers={"X-API-Key": "test-key"},
                    json={"text": sample_text},
                )
                assert embed_resp.status_code == 200
                embed_body = embed_resp.json()
                assert embed_body["dimension"] == EMBEDDING_DIMENSION
                assert len(embed_body["embedding"]) == EMBEDDING_DIMENSION
                pt_vec = np.asarray(pt_model.encode(sample_text, convert_to_tensor=False), dtype=np.float32)
                onnx_vec = np.asarray(embed_body["embedding"], dtype=np.float32)
                assert float(np.max(np.abs(pt_vec - onnx_vec))) < 1e-4

                # 2. /api/v1/analyze/full live PDF + ONNX verification
                pdf_bytes = _build_valid_pdf_bytes(
                    [
                        "Alex Mercer",
                        "alex.mercer@example.com | +1-555-010-2030",
                        "Summary",
                        "Senior Software Engineer with 6 years building Python, FastAPI, PostgreSQL, and Docker systems.",
                        "Skills",
                        "Python, FastAPI, PostgreSQL, Docker, Kubernetes, Git, REST APIs, SQL",
                        "Experience",
                        "Senior Engineer - CloudCore (2022 - Present)",
                        "- Built FastAPI and PostgreSQL microservices deployed with Docker and Kubernetes.",
                        "Education",
                        "B.S. Computer Science (2019)",
                    ]
                )
                analyze_resp = live_client.post(
                    "/api/v1/analyze/full",
                    headers={"X-API-Key": "test-key"},
                    files={"file": ("resume.pdf", pdf_bytes, "application/pdf")},
                    data={
                        "job_title": "Senior Python Backend Engineer",
                        "job_description": (
                            "Requirements: Python, FastAPI, PostgreSQL, Docker, REST APIs, Git. "
                            "Preferred: Kubernetes, SQL optimization."
                        ),
                    },
                )
                assert analyze_resp.status_code == 200
                data = analyze_resp.json()
                assert 0 <= data["overall_score"] <= 100
                assert 0.0 <= data["semantic_score"] <= 100.0
                assert "ats_score" in data and "skill_gap" in data and "recommendations" in data
                assert "Python" in data["skill_gap"]["matching"]
                assert "FastAPI" in data["skill_gap"]["matching"]
        finally:
            main_mod.app.dependency_overrides.clear()
            ModelManager.unload()
