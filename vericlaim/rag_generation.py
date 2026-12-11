"""Contract-grounded generation on top of deterministic clause retrieval."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .models import ContractClause, EvidenceStore
from .ollama_client import OllamaError, chat_json, ollama_enabled
from .schema_validation import validate_contract


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
RAG_SCHEMA_PATH = REPOSITORY_ROOT / "contracts" / "rag-response.schema.json"


@dataclass(frozen=True)
class RagAnalysis:
    status: str
    decision_hint: str | None = None
    explanation: str | None = None
    evidence_ids: tuple[str, ...] = ()
    contract_clauses: tuple[str, ...] = ()
    confidence: float | None = None
    error: str | None = None
    model: str | None = None
    latency_ms: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "decision_hint": self.decision_hint,
            "explanation": self.explanation,
            "evidence_ids": list(self.evidence_ids),
            "contract_clauses": list(self.contract_clauses),
            "confidence": self.confidence,
            "error": self.error,
            "model": self.model,
            "latency_ms": self.latency_ms,
        }


def _rag_schema() -> dict[str, Any]:
    return json.loads(RAG_SCHEMA_PATH.read_text(encoding="utf-8"))


def _messages(store: EvidenceStore, clauses: tuple[ContractClause, ...]) -> list[dict[str, str]]:
    evidence = [item.to_dict() for item in store.evidences if item.source_type != "contract"]
    context = {
        "claim_id": store.claim_id,
        "evidence": evidence,
        "retrieved_clauses": [clause.to_dict() for clause in clauses],
        "allowed_evidence_ids": [item["evidence_id"] for item in evidence],
        "allowed_contract_clauses": [clause.clause_id for clause in clauses],
    }
    return [
        {
            "role": "system",
            "content": (
                "Tu es un assistant d'analyse contractuelle. Utilise uniquement le contexte fourni. "
                "Ne crée aucune preuve ni clause. Retourne uniquement le JSON conforme au schema. "
                "La décision finale reste contrôlée par un moteur Python déterministe."
            ),
        },
        {
            "role": "user",
            "content": json.dumps(context, ensure_ascii=False),
        },
    ]


def _validate_citations(
    result: dict[str, Any],
    store: EvidenceStore,
    clauses: tuple[ContractClause, ...],
) -> None:
    validate_contract("rag-response", result)
    known_evidence = {
        item.evidence_id for item in store.evidences if item.source_type != "contract"
    }
    known_clauses = {clause.clause_id for clause in clauses}
    unknown_evidence = set(result["evidence_ids"]) - known_evidence
    unknown_clauses = set(result["contract_clauses"]) - known_clauses
    if unknown_evidence or unknown_clauses:
        raise ValueError(
            "citation_invalid: "
            f"evidence={sorted(unknown_evidence)}, clauses={sorted(unknown_clauses)}"
        )


def generate_rag_analysis(
    store: EvidenceStore,
    clauses: tuple[ContractClause, ...],
) -> RagAnalysis:
    """Generate a validated contract explanation or return an observable fallback."""
    if not ollama_enabled():
        return RagAnalysis(status="disabled", error="Ollama is disabled by configuration.")

    started = time.perf_counter()
    model = None
    try:
        import os

        model = os.environ.get("VERICLAIM_OLLAMA_MODEL", "qwen2.5:3b")
        result = chat_json(_messages(store, clauses), _rag_schema(), model=model)
        _validate_citations(result, store, clauses)
    except (OllamaError, OSError, ValueError, json.JSONDecodeError) as exc:
        return RagAnalysis(
            status="fallback",
            error=str(exc),
            model=model,
            latency_ms=round((time.perf_counter() - started) * 1000, 2),
        )

    return RagAnalysis(
        status="ok",
        decision_hint=result["decision_hint"],
        explanation=result["explanation"],
        evidence_ids=tuple(result["evidence_ids"]),
        contract_clauses=tuple(result["contract_clauses"]),
        confidence=float(result["confidence"]),
        model=model,
        latency_ms=round((time.perf_counter() - started) * 1000, 2),
    )
