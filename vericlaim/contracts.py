"""Shared transformations for evidence crossing the Person A/Person B boundary."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


EVIDENCE_ATTRIBUTE_ALIASES = {
    "estimated_amount_eur": "amount_eur",
    "repair_estimate_amount_eur": "amount_eur",
    "repair_zone": "zone",
    "description": "incident_description",
}


def normalize_evidence_attributes(attributes: Mapping[str, Any]) -> dict[str, Any]:
    """Convert source-specific evidence keys to the single shared vocabulary."""
    normalized = dict(attributes)
    for source_name, canonical_name in EVIDENCE_ATTRIBUTE_ALIASES.items():
        if canonical_name not in normalized and source_name in normalized:
            normalized[canonical_name] = normalized[source_name]
        normalized.pop(source_name, None)
    coverage = normalized.get("coverage")
    if isinstance(coverage, str):
        normalized["coverage"] = [coverage]
    return normalized
