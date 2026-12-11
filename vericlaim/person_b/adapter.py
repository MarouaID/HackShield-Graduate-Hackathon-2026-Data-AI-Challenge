"""Normalize Person A evidence attributes for the shared EvidenceStore contract."""

from __future__ import annotations

from collections.abc import Iterable

from ..contracts import normalize_evidence_attributes
from ..models import Evidence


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
