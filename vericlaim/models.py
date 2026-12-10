"""Shared internal data models used by both team members."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Attachment:
    type: str
    path: str


@dataclass
class ClaimCase:
    claim_id: str
    policy_id: str | None
    incident_date: str
    incident_type: str | None
    description: str
    estimated_amount_eur: float
    attachments: list[Attachment] = field(default_factory=list)


@dataclass
class Evidence:
    evidence_id: str
    source_type: str
    source_ref: str
    claim: str
    confidence: float
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass
class ContractClause:
    clause_id: str
    title: str
    text: str
    source_ref: str


@dataclass
class Policy:
    policy_id: str
    effective_from: str
    effective_to: str
    coverage: list[str]
    deductible_eur: float
