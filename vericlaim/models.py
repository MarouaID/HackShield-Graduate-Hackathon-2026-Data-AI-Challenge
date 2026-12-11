from __future__ import annotations

from dataclasses import dataclass, field
import math
from pathlib import Path
import re
from typing import Any


SOURCE_TYPES = {"form", "image", "pdf", "audio", "contract"}
CONSISTENCY_STATUSES = {"consistent", "ambiguous", "inconsistent"}


@dataclass(frozen=True)
class Attachment:
    type: str
    path: Path

    def to_dict(self) -> dict[str, str]:
        return {"type": self.type, "path": str(self.path)}


@dataclass(frozen=True)
class Policy:
    policy_id: str
    product: str
    effective_from: str
    effective_to: str
    coverage: tuple[str, ...]
    deductible_eur: float

    def covers_collision(self) -> bool:
        return "collision_damage" in self.coverage or any(
            "collision" in item.lower() for item in self.coverage
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "policy_id": self.policy_id,
            "product": self.product,
            "effective_from": self.effective_from,
            "effective_to": self.effective_to,
            "coverage": list(self.coverage),
            "deductible_eur": self.deductible_eur,
        }


@dataclass(frozen=True)
class ClaimCase:
    claim_id: str
    domain: str
    policy_id: str | None
    incident_date: str
    incident_type: str | None
    description: str
    estimated_amount_eur: float
    attachments: tuple[Attachment, ...]
    policy: Policy | None = None
    source_path: Path | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "domain": self.domain,
            "policy_id": self.policy_id,
            "incident_date": self.incident_date,
            "incident_type": self.incident_type,
            "description": self.description,
            "estimated_amount_eur": self.estimated_amount_eur,
            "attachments": [attachment.to_dict() for attachment in self.attachments],
            "policy": self.policy.to_dict() if self.policy else None,
        }


@dataclass(frozen=True)
class Evidence:
    evidence_id: str
    source_type: str
    source_ref: str
    claim: str
    confidence: float
    attributes: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "evidence_id": self.evidence_id,
            "source_type": self.source_type,
            "source_ref": self.source_ref,
            "claim": self.claim,
            "confidence": self.confidence,
            "attributes": self.attributes,
        }


@dataclass(frozen=True)
class ContractClause:
    clause_id: str
    title: str
    text: str
    source_ref: str

    def to_dict(self) -> dict[str, str]:
        return {
            "clause_id": self.clause_id,
            "title": self.title,
            "text": self.text,
            "source_ref": self.source_ref,
        }


@dataclass(frozen=True)
class RetrievalResult:
    query: str
    clauses: tuple[ContractClause, ...]
    status: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "status": self.status,
            "clauses": [clause.to_dict() for clause in self.clauses],
        }


@dataclass(frozen=True)
class ExtractionResult:
    status: str
    evidences: tuple[Evidence, ...] = ()
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "evidences": [evidence.to_dict() for evidence in self.evidences],
            "error": self.error,
        }


@dataclass(frozen=True)
class ConsistencyReport:
    status: str
    issues: tuple[str, ...] = ()
    signal_codes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {"status": self.status, "issues": list(self.issues)}


@dataclass(frozen=True)
class FraudAssessment:
    score: float
    signals: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {"score": self.score, "signals": list(self.signals)}


REVIEW_ROUTES = {"human_review", "fraud_review"}
REVIEW_PRIORITIES = {"low", "medium", "high"}
REVIEW_STATUSES = {"open", "in_progress", "resolved"}


@dataclass(frozen=True)
class HumanReviewCase:
    claim_id: str
    reason: str
    route: str
    priority: str
    status: str
    requested_actions: tuple[str, ...]

    def validate(self) -> None:
        if not self.claim_id:
            raise ValueError("human review claim_id is required")
        if self.route not in REVIEW_ROUTES:
            raise ValueError(f"invalid review route: {self.route}")
        if self.priority not in REVIEW_PRIORITIES:
            raise ValueError(f"invalid review priority: {self.priority}")
        if self.status not in REVIEW_STATUSES:
            raise ValueError(f"invalid review status: {self.status}")
        if not self.reason:
            raise ValueError("human review reason is required")
        if not self.requested_actions:
            raise ValueError("human review requested_actions cannot be empty")

    def to_dict(self) -> dict[str, Any]:
        self.validate()
        return {
            "claim_id": self.claim_id,
            "reason": self.reason,
            "route": self.route,
            "priority": self.priority,
            "status": self.status,
            "requested_actions": list(self.requested_actions),
        }


@dataclass(frozen=True)
class EvidenceStore:
    claim_id: str
    domain: str
    evidences: tuple[Evidence, ...]
    fraud: FraudAssessment
    consistency: ConsistencyReport

    def validate(self) -> None:
        if not self.claim_id:
            raise ValueError("claim_id is required")
        if self.domain != "auto":
            raise ValueError("domain must be auto")
        if not math.isfinite(self.fraud.score) or not 0 <= self.fraud.score <= 1:
            raise ValueError("fraud.score must be between 0 and 1")
        if self.consistency.status not in CONSISTENCY_STATUSES:
            raise ValueError("invalid consistency.status")

        identifiers: set[str] = set()
        for evidence in self.evidences:
            if not re.fullmatch(r"ev-[a-z0-9-]+", evidence.evidence_id):
                raise ValueError(f"invalid evidence_id: {evidence.evidence_id}")
            if evidence.evidence_id in identifiers:
                raise ValueError(f"duplicate evidence_id: {evidence.evidence_id}")
            identifiers.add(evidence.evidence_id)
            if evidence.source_type not in SOURCE_TYPES:
                raise ValueError(f"invalid source_type: {evidence.source_type}")
            if not evidence.source_ref:
                raise ValueError(f"missing source_ref: {evidence.evidence_id}")
            if not evidence.claim:
                raise ValueError(f"missing claim: {evidence.evidence_id}")
            if not math.isfinite(evidence.confidence) or not 0 <= evidence.confidence <= 1:
                raise ValueError(f"invalid confidence: {evidence.evidence_id}")

    def to_dict(self) -> dict[str, Any]:
        self.validate()
        return {
            "claim_id": self.claim_id,
            "domain": self.domain,
            "evidences": [evidence.to_dict() for evidence in self.evidences],
            "fraud": self.fraud.to_dict(),
            "consistency": self.consistency.to_dict(),
        }


@dataclass(frozen=True)
class Decision:
    claim_id: str
    decision: str
    route: str
    fraud_score: float
    fraud_signals: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    contract_clauses: tuple[str, ...]
    confidence: float
    eligible_amount_eur: float | None
    explanation: str

    @property
    def citations(self) -> tuple[str, ...]:
        return self.evidence_ids + self.contract_clauses

    def validate(self, evidence_store: EvidenceStore) -> None:
        evidence_store.validate()
        if self.claim_id != evidence_store.claim_id:
            raise ValueError("decision claim_id does not match EvidenceStore")
        known_evidence = {evidence.evidence_id for evidence in evidence_store.evidences}
        known_clauses = {
            str(evidence.attributes["clause_id"])
            for evidence in evidence_store.evidences
            if evidence.source_type == "contract" and evidence.attributes.get("clause_id")
        }
        for evidence_id in self.evidence_ids:
            if evidence_id not in known_evidence:
                raise ValueError(f"citation_invalid: {evidence_id}")
        for clause_id in self.contract_clauses:
            if clause_id not in known_clauses:
                raise ValueError(f"citation_invalid: {clause_id}")
        if not math.isfinite(self.fraud_score) or not 0 <= self.fraud_score <= 1:
            raise ValueError("fraud_score must be between 0 and 1")
        if not math.isfinite(self.confidence) or not 0 <= self.confidence <= 1:
            raise ValueError("confidence must be between 0 and 1")
        if self.route not in {"automatic", "human_review", "fraud_review"}:
            raise ValueError(f"invalid decision route: {self.route}")
        if self.decision not in {"covered", "not_covered", "undetermined"}:
            raise ValueError(f"invalid decision outcome: {self.decision}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "decision": self.decision,
            "route": self.route,
            "fraud_score": self.fraud_score,
            "fraud_signals": list(self.fraud_signals),
            "eligible_amount_eur": self.eligible_amount_eur,
            "evidence_ids": list(self.evidence_ids),
            "contract_clauses": list(self.contract_clauses),
            "citations": list(self.citations),
            "confidence": self.confidence,
            "needs_human_review": self.route != "automatic",
            "explanation": self.explanation,
        }
