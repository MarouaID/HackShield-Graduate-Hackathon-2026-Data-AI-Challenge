from __future__ import annotations

from datetime import date

from .models import (
    ClaimCase,
    ConsistencyReport,
    Evidence,
    EvidenceStore,
    FraudAssessment,
)


def _first_attribute(evidences: list[Evidence], key: str):
    for evidence in evidences:
        if key in evidence.attributes:
            return evidence.attributes[key]
    return None


def audit_consistency(
    claim: ClaimCase,
    evidences: list[Evidence],
) -> ConsistencyReport:
    """Compare only explicit structured fields; do not ask an LLM to score fraud."""
    if claim.incident_type == "mechanical_failure":
        return ConsistencyReport(status="consistent")

    issues: list[str] = []
    signal_codes: list[str] = []
    estimate_date = _first_attribute(evidences, "estimate_date")
    if estimate_date:
        if date.fromisoformat(str(estimate_date)) < date.fromisoformat(claim.incident_date):
            signal_codes.append("date_inconsistency")
            issues.append("La date du devis est antérieure à la date déclarée du sinistre.")

    document_amount = next(
        (
            evidence.attributes.get("amount_eur")
            for evidence in evidences
            if evidence.source_type == "pdf" and "amount_eur" in evidence.attributes
        ),
        None,
    )
    if document_amount is not None:
        difference = abs(float(document_amount) - claim.estimated_amount_eur)
        tolerance = max(100.0, claim.estimated_amount_eur * 0.10)
        if difference > tolerance:
            signal_codes.append("amount_inconsistency")
            issues.append("Le montant déclaré diffère significativement du devis.")

    has_document = any(evidence.source_type == "pdf" for evidence in evidences)
    if not has_document:
        signal_codes.append("missing_document")
        issues.append("Le devis ou document justificatif est manquant.")

    if "date_inconsistency" in signal_codes or "amount_inconsistency" in signal_codes:
        status = "inconsistent"
    elif signal_codes:
        status = "ambiguous"
    else:
        status = "consistent"
    return ConsistencyReport(
        status=status,
        issues=tuple(issues),
        signal_codes=tuple(signal_codes),
    )


def score_fraud(
    claim: ClaimCase,
    consistency: ConsistencyReport,
    evidences: list[Evidence],
) -> FraudAssessment:
    """Return an elementary, explainable score in the [0, 1] interval."""
    del claim, evidences
    score = 0.12
    weights = {
        "date_inconsistency": 0.40,
        "amount_inconsistency": 0.30,
        "missing_document": 0.20,
        "other_anomaly": 0.10,
    }
    for signal in consistency.signal_codes:
        score += weights.get(signal, weights["other_anomaly"])
    return FraudAssessment(score=min(1.0, round(score, 2)), signals=consistency.signal_codes)


def build_evidence_store(
    claim: ClaimCase,
    evidences: list[Evidence],
    fraud: FraudAssessment,
    consistency: ConsistencyReport,
) -> EvidenceStore:
    store = EvidenceStore(
        claim_id=claim.claim_id,
        domain=claim.domain,
        evidences=tuple(evidences),
        fraud=fraud,
        consistency=consistency,
    )
    store.validate()
    return store
