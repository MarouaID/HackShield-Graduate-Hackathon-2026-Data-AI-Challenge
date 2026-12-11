from __future__ import annotations

from pathlib import Path
from typing import Any

from .analysis import audit_consistency, build_evidence_store, score_fraud
from .extractors import extract_document, extract_form, extract_policy
from .loader import load_claim
from .models import ClaimCase, ContractClause, Decision, Evidence, HumanReviewCase
from .person_b.adapter import normalize_evidences
from .rag import load_contract, retrieve_clauses


def _first_attribute(evidences: list[Evidence], key: str):
    preferred = [evidence for evidence in evidences if evidence.source_type == "pdf"]
    for evidence in preferred + evidences:
        if key in evidence.attributes:
            return evidence.attributes[key]
    return None


def _collect_clauses(
    claim: ClaimCase,
    consistency,
    clauses: tuple[ContractClause, ...],
) -> tuple[ContractClause, ...]:
    queries = [f"{claim.incident_type or ''} {claim.description}"]
    if claim.incident_type == "mechanical_failure":
        queries.append("mechanical failure")
    elif consistency.status == "inconsistent":
        queries.append("material contradictions date amount fraud review")
    elif "missing_document" in consistency.signal_codes:
        queries.append("missing evidence document human review")
    elif claim.policy and claim.policy.covers_collision():
        queries.append("collision deductible franchise")

    selected: dict[str, ContractClause] = {}
    for query in queries:
        result = retrieve_clauses(query, clauses, top_k=3)
        for clause in result.clauses:
            selected[clause.clause_id] = clause
    return tuple(selected[key] for key in sorted(selected))


def _supporting_evidence_ids(evidences: list[Evidence]) -> tuple[str, ...]:
    preferred = [
        evidence.evidence_id
        for evidence in evidences
        if evidence.source_type in {"form", "pdf", "contract"}
    ]
    return tuple(preferred)


def _make_decision(
    claim: ClaimCase,
    evidences: list[Evidence],
    store,
    clauses: tuple[ContractClause, ...],
) -> Decision:
    clause_ids = {clause.clause_id for clause in clauses}
    evidence_ids = _supporting_evidence_ids(evidences)
    report = store.consistency
    fraud = store.fraud

    if claim.incident_type == "mechanical_failure":
        decision = "not_covered"
        route = "automatic"
        required_clauses = ("C-02",)
        eligible_amount = 0.0
        confidence = 0.96
        explanation = "La panne mécanique sans collision assurée est exclue par le contrat."
    elif report.status == "inconsistent":
        decision = "undetermined"
        route = "fraud_review"
        required_clauses = ("C-01", "C-04") if claim.incident_type == "collision" else ("C-04",)
        eligible_amount = None
        confidence = 0.68
        explanation = "Des contradictions entre la déclaration et le devis imposent une revue fraude."
    elif "missing_document" in report.signal_codes:
        decision = "undetermined"
        route = "human_review"
        required_clauses = ("C-03",)
        eligible_amount = None
        confidence = 0.62
        explanation = "Une pièce justificative importante manque ; le dossier doit être revu par un humain."
    elif claim.incident_type == "collision" and claim.policy and claim.policy.covers_collision():
        decision = "covered"
        route = "automatic"
        required_clauses = ("C-01", "C-05")
        documented_amount = _first_attribute(evidences, "amount_eur")
        gross_amount = float(documented_amount if documented_amount is not None else claim.estimated_amount_eur)
        eligible_amount = max(0.0, gross_amount - claim.policy.deductible_eur)
        confidence = 0.91
        explanation = (
            f"Collision couverte. Le montant éligible est {gross_amount:g} EUR "
            f"moins la franchise de {claim.policy.deductible_eur:g} EUR."
        )
    else:
        decision = "undetermined"
        route = "human_review"
        required_clauses = ("C-03",)
        eligible_amount = None
        confidence = 0.55
        explanation = "Les éléments disponibles ne suffisent pas pour une décision automatique."

    missing_clauses = [clause_id for clause_id in required_clauses if clause_id not in clause_ids]
    if missing_clauses:
        raise ValueError(f"citation_invalid: missing clauses {missing_clauses}")
    result = Decision(
        claim_id=claim.claim_id,
        decision=decision,
        route=route,
        fraud_score=fraud.score,
        fraud_signals=fraud.signals,
        evidence_ids=evidence_ids,
        contract_clauses=required_clauses,
        confidence=confidence,
        eligible_amount_eur=eligible_amount,
        explanation=explanation,
    )
    result.validate(store, clauses)
    return result


def _build_human_review_case(
    claim: ClaimCase,
    decision: Decision,
) -> HumanReviewCase | None:
    if decision.route == "human_review":
        return HumanReviewCase(
            claim_id=claim.claim_id,
            reason="repair_document_missing",
            route="human_review",
            priority="medium",
            status="open",
            requested_actions=("request_document",),
        )
    if decision.route == "fraud_review":
        return HumanReviewCase(
            claim_id=claim.claim_id,
            reason="material_inconsistency",
            route="fraud_review",
            priority="high",
            status="open",
            requested_actions=("review_contradictions", "request_clarification"),
        )
    return None


def run_claim(
    claim_path: str | Path,
    policies_path: str | Path | None,
    contract_path: str | Path,
    claim_id: str | None = None,
) -> dict[str, Any]:
    claim = load_claim(claim_path, policies_path, claim_id=claim_id)
    clauses = load_contract(contract_path)
    evidences = normalize_evidences(extract_form(claim) + extract_policy(claim))
    extraction_errors: list[str] = []
    for attachment in claim.attachments:
        if attachment.type != "pdf":
            continue
        extraction = extract_document(attachment, claim)
        evidences.extend(normalize_evidences(extraction.evidences))
        if extraction.error:
            extraction_errors.append(extraction.error)

    consistency = audit_consistency(claim, evidences)
    fraud = score_fraud(claim, consistency, evidences)
    store = build_evidence_store(claim, evidences, fraud, consistency)
    selected_clauses = _collect_clauses(claim, consistency, clauses)
    decision = _make_decision(claim, evidences, store, selected_clauses)
    review_case = _build_human_review_case(claim, decision)
    output = {
        "claim": claim.to_dict(),
        "evidence_store": store.to_dict(),
        "retrieval": {
            "clauses": [clause.to_dict() for clause in selected_clauses],
        },
        "decision": decision.to_dict(),
    }
    if review_case:
        output["human_review_case"] = review_case.to_dict()
    if extraction_errors:
        output["extraction_errors"] = extraction_errors
    return output
