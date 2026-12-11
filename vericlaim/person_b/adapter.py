"""Normalize Person A evidence attributes for the shared EvidenceStore contract."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from ..models import Evidence


def normalize_evidence_attributes(attributes: Mapping[str, Any]) -> dict[str, Any]:
    """Map source-specific names to the canonical EvidenceStore names."""
    normalized = dict(attributes)
    aliases = {
        "estimated_amount_eur": "amount_eur",
        "repair_estimate_amount_eur": "amount_eur",
        "repair_zone": "zone",
    }
    for source_name, canonical_name in aliases.items():
        if canonical_name not in normalized and source_name in normalized:
            normalized[canonical_name] = normalized[source_name]
    return normalized


def normalize_evidence(evidence: Evidence) -> Evidence:
    """Return an Evidence object using the shared attribute convention."""
    return Evidence(
        evidence_id=evidence.evidence_id,
        source_type=evidence.source_type,
        source_ref=evidence.source_ref,
        claim=evidence.claim,
        confidence=evidence.confidence,
        attributes=normalize_evidence_attributes(evidence.attributes),
    )


def normalize_evidences(evidences: Iterable[Evidence]) -> list[Evidence]:
    return [normalize_evidence(evidence) for evidence in evidences]
