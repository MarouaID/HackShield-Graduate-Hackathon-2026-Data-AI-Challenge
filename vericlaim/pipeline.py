"""Deterministic orchestration for the VeriClaim prototype.

Extractors may read their assigned files. The final decision function receives
only a validated EvidenceStore, including retrieved contract clauses.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from .analysis import audit_consistency, build_evidence_store, score_fraud
from .extractors import extract_document, extract_form, extract_policy
from .loader import load_claim
from .models import (
    ClaimCase,
    ContractClause,
    Decision,
    Evidence,
    EvidenceStore,
    HumanReviewCase,
)
from .person_b.adapter import normalize_evidences
from .rag import load_contract, retrieve_clauses
from .rag_generation import generate_rag_analysis
from .schema_validation import validate_contract


def _attribute(store: EvidenceStore, name: str, source_type: str | None = None) -> Any:
    for evidence in store.evidences:
        if source_type and evidence.source_type != source_type:
            continue
        if name in evidence.attributes:
            return evidence.attributes[name]
    return None


def _collect_clauses(
    store: EvidenceStore,
    clauses: tuple[ContractClause, ...],
) -> tuple[ContractClause, ...]:
    """Retrieve clauses using structured evidence, not raw attachments."""
    incident_type = str(_attribute(store, "incident_type") or "")
    description = str(_attribute(store, "incident_description") or "")
    queries = [f"{incident_type} {description}"]
    if incident_type == "mechanical_failure":
        queries.append("mechanical failure")
    if store.consistency.status == "inconsistent":
        queries.append("material contradictions date amount fraud review")
    elif (
        store.consistency.status == "ambiguous"
        or incident_type not in {"collision", "mechanical_failure"}
        or "missing_document" in store.fraud.signals
        or not _attribute(store, "amount_eur", "pdf")
        or not _attribute(store, "deductible_eur", "contract")
        or not _attribute(store, "effective_from", "contract")
        or not _attribute(store, "effective_to", "contract")
    ):
        # Unsupported or ambiguous types fall back to human review in
        # _make_decision and therefore must retrieve the evidence requirement
        # clause before citation validation. This prevents the portal from
        # producing citation_invalid for a safe abstention.
        queries.append("missing evidence document human review")
    elif "collision_damage" in (_attribute(store, "coverage", "contract") or []):
        queries.append("collision deductible franchise")

    selected: dict[str, ContractClause] = {}
    for query in queries:
        result = retrieve_clauses(query, clauses, top_k=3)
        for clause in result.clauses:
            selected[clause.clause_id] = clause
    return tuple(selected[key] for key in sorted(selected))


def _with_clause_evidence(
    store: EvidenceStore,
    clauses: tuple[ContractClause, ...],
) -> EvidenceStore:
    """Put retrieved contract text inside the same validated decision boundary."""
    clause_evidence = [
        Evidence(
            evidence_id=f"ev-contract-{clause.clause_id.lower()}",
            source_type="contract",
            source_ref=clause.source_ref,
            claim=clause.text,
            confidence=1.0,
            attributes={"clause_id": clause.clause_id, "title": clause.title},
        )
        for clause in clauses
    ]
    return EvidenceStore(
        claim_id=store.claim_id,
        domain=store.domain,
        evidences=store.evidences + tuple(clause_evidence),
        fraud=store.fraud,
        consistency=store.consistency,
    )


def _evidence_ids_for_decision(store: EvidenceStore, outcome: str) -> tuple[str, ...]:
    """Select the small set of claim facts that support this outcome."""
    wanted: set[str] = set()
    for evidence in store.evidences:
        attrs = evidence.attributes
        if evidence.source_type == "contract":
            continue
        if outcome == "covered" and (
            "incident_type" in attrs
            or "incident_date" in attrs
            or "amount_eur" in attrs
            or "coverage" in attrs
            or "deductible_eur" in attrs
        ):
            wanted.add(evidence.evidence_id)
        elif outcome == "not_covered" and (
            "incident_type" in attrs or "coverage" in attrs
        ):
            wanted.add(evidence.evidence_id)
        elif outcome == "undetermined" and (
            "repair_estimate_attached" in attrs
            or "incident_type" in attrs
            or "incident_date" in attrs
            or "estimate_date" in attrs
            or "amount_eur" in attrs
        ):
            wanted.add(evidence.evidence_id)
    return tuple(sorted(wanted))


def _make_decision(store: EvidenceStore) -> Decision:
    """Arbitrate from EvidenceStore alone; this function cannot access files."""
    store.validate()
    incident_type = str(_attribute(store, "incident_type") or "")
    coverage = _attribute(store, "coverage", "contract") or []
    deductible = _attribute(store, "deductible_eur", "contract")
    report = store.consistency

    if report.status == "inconsistent":
        outcome, route = "undetermined", "fraud_review"
        required_clauses = ("C-01", "C-04") if incident_type == "collision" else ("C-04",)
        eligible_amount, confidence = None, 0.68
        explanation = "Des contradictions entre les preuves imposent une revue humaine spécialisée."
    elif "missing_document" in store.fraud.signals:
        outcome, route = "undetermined", "human_review"
        required_clauses = ("C-03",)
        eligible_amount, confidence = None, 0.62
        explanation = "Une pièce justificative importante manque ; le dossier doit être revu par un humain."
    elif incident_type == "mechanical_failure":
        outcome, route = "not_covered", "automatic"
        required_clauses = ("C-02",)
        eligible_amount, confidence = 0.0, 0.96
        explanation = "La panne mécanique déclarée est exclue par le contrat synthétique."
    elif incident_type == "collision" and "collision_damage" in coverage:
        policy_start = _attribute(store, "effective_from", "contract")
        policy_end = _attribute(store, "effective_to", "contract")
        incident_date = _attribute(store, "incident_date", "form")
        if not policy_start or not policy_end or not incident_date:
            outcome, route = "undetermined", "human_review"
            required_clauses = ("C-03",)
            eligible_amount, confidence = None, 0.55
            explanation = "Les dates nécessaires pour vérifier la période de garantie manquent."
        else:
            within_policy = date.fromisoformat(str(policy_start)) <= date.fromisoformat(str(incident_date)) <= date.fromisoformat(str(policy_end))
            if not within_policy:
                outcome, route = "not_covered", "automatic"
                required_clauses = ("C-01",)
                eligible_amount, confidence = 0.0, 0.90
                explanation = "La date déclarée du sinistre se situe hors de la période de validité de la police."
            elif deductible is None:
                outcome, route = "undetermined", "human_review"
                required_clauses = ("C-03",)
                eligible_amount, confidence = None, 0.55
                explanation = "La franchise de la police n'a pas pu être vérifiée."
            else:
                documented_amount = _attribute(store, "amount_eur", "pdf")
                if documented_amount is None:
                    outcome, route = "undetermined", "human_review"
                    required_clauses = ("C-03",)
                    eligible_amount, confidence = None, 0.55
                    explanation = "Le montant du devis n'a pas pu être vérifié ; une revue humaine est nécessaire."
                else:
                    outcome, route = "covered", "automatic"
                    required_clauses = ("C-01", "C-05")
                    gross_amount = float(documented_amount)
                    eligible_amount = max(0.0, gross_amount - float(deductible))
                    confidence = 0.91
                    explanation = (
                        f"Collision couverte. Le montant éligible est {gross_amount:g} EUR "
                        f"moins la franchise de {float(deductible):g} EUR."
                    )
    else:
        outcome, route = "undetermined", "human_review"
        required_clauses = ("C-03",)
        eligible_amount, confidence = None, 0.55
        explanation = "Les éléments structurés disponibles ne suffisent pas à prendre une décision automatique."

    available_clauses = {
        str(evidence.attributes.get("clause_id"))
        for evidence in store.evidences
        if evidence.source_type == "contract" and evidence.attributes.get("clause_id")
    }
    missing = [clause_id for clause_id in required_clauses if clause_id not in available_clauses]
    if missing:
        raise ValueError(f"citation_invalid: missing clauses {missing}")

    decision = Decision(
        claim_id=store.claim_id,
        decision=outcome,
        route=route,
        fraud_score=store.fraud.score,
        fraud_signals=store.fraud.signals,
        evidence_ids=_evidence_ids_for_decision(store, outcome),
        contract_clauses=required_clauses,
        confidence=confidence,
        eligible_amount_eur=eligible_amount,
        explanation=explanation,
    )
    decision.validate(store)
    return decision


def _build_human_review_case(decision: Decision) -> HumanReviewCase | None:
    if decision.route == "human_review":
        document_missing = "missing_document" in decision.fraud_signals
        case = HumanReviewCase(
            claim_id=decision.claim_id,
            reason="repair_document_missing" if document_missing else "missing_or_insufficient_evidence",
            route="human_review",
            priority="medium",
            status="open",
            requested_actions=("request_document",) if document_missing else ("review_evidence",),
        )
    elif decision.route == "fraud_review":
        case = HumanReviewCase(
            claim_id=decision.claim_id,
            reason="material_inconsistency",
            route="fraud_review",
            priority="high",
            status="open",
            requested_actions=("review_contradictions", "request_clarification"),
        )
    else:
        return None
    case.validate()
    return case


def run_claim(
    claim_path: str | Path,
    policies_path: str | Path | None,
    contract_path: str | Path,
    claim_id: str | None = None,
) -> dict[str, Any]:
    """Run validation, extraction, retrieval, analysis, and blind arbitration."""
    claim = load_claim(claim_path, policies_path, claim_id=claim_id)
    validate_contract("claim-case", claim.to_dict())
    clauses = load_contract(contract_path)
    evidences = normalize_evidences(extract_form(claim) + extract_policy(claim))
    extraction_errors: list[str] = []
    pdf_documents: list[dict[str, str]] = []
    for attachment in claim.attachments:
        if attachment.type != "pdf":
            continue
        extraction_status = "unknown"
        extraction = extract_document(attachment, claim)
        extraction_status = extraction.status
        pdf_documents.append({"name": attachment.path.name, "status": extraction_status})
        evidences.extend(normalize_evidences(list(extraction.evidences)))
        if extraction.error:
            extraction_errors.append(extraction.error)

    consistency = audit_consistency(claim, evidences)
    fraud = score_fraud(claim, consistency, evidences)
    evidence_store = build_evidence_store(claim, evidences, fraud, consistency)
    validate_contract("evidence-store", evidence_store.to_dict())
    selected_clauses = _collect_clauses(evidence_store, clauses)
    decision_store = _with_clause_evidence(evidence_store, selected_clauses)
    decision_store.validate()
    validate_contract("evidence-store", decision_store.to_dict())
    rag_analysis = generate_rag_analysis(decision_store, selected_clauses)
    decision = _make_decision(decision_store)
    validate_contract("decision", decision.to_dict())
    review_case = _build_human_review_case(decision)
    if review_case:
        validate_contract("human-review", review_case.to_dict())

    pdf_status = "not_provided"
    if pdf_documents:
        pdf_status = "ok" if all(item["status"] == "ok" for item in pdf_documents) else "partial"
    pipeline_trace = {
        "input_validation": "ok",
        "pdf_extraction": {
            "status": pdf_status,
            "documents": pdf_documents,
            "error_count": len(extraction_errors),
        },
        "retrieval": {
            "status": "found" if selected_clauses else "not_found",
            "clauses": [clause.clause_id for clause in selected_clauses],
        },
        "ollama": {
            "status": rag_analysis.status,
            "model": rag_analysis.model,
            "latency_ms": rag_analysis.latency_ms,
            "citations_valid": rag_analysis.status == "ok",
            "error": rag_analysis.error,
        },
        "decision_engine": "deterministic",
        "decision_citations_valid": True,
    }

    output: dict[str, Any] = {
        "claim": {
            "claim_id": claim.claim_id,
            "domain": claim.domain,
            "policy_id": claim.policy_id,
            "incident_date": claim.incident_date,
            "incident_type": claim.incident_type,
            "description": claim.description,
            "estimated_amount_eur": claim.estimated_amount_eur,
        },
        "evidence_store": decision_store.to_dict(),
        "retrieval": {"clauses": [clause.to_dict() for clause in selected_clauses]},
        "rag_analysis": rag_analysis.to_dict(),
        "pipeline_trace": pipeline_trace,
        "decision": decision.to_dict(),
    }
    if review_case:
        output["human_review_case"] = review_case.to_dict()
    if extraction_errors:
        output["extraction_errors"] = extraction_errors
    return output
