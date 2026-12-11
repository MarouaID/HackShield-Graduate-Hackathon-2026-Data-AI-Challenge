"""Run a reproducible evaluation of the four synthetic VeriClaim cases.

This small reference set is a functional check, not a statistically valid
estimate of real-world fraud or extraction performance.
"""

from __future__ import annotations

import json
import statistics
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from vericlaim.pipeline import run_claim


DATASET = ROOT / "data" / "synthetic-dataset"
CLAIMS = DATASET / "claims.json"
POLICIES = DATASET / "policies.json"
CONTRACT = DATASET / "contracts" / "auto-policy-synthetic.md"
OUTPUT = ROOT / "results" / "evaluation-latest.json"
REPETITIONS = 20

EXPECTED = {
    "CLM-SYN-001": {"decision": "covered", "route": "automatic", "clauses": {"C-01", "C-05"}},
    "CLM-SYN-002": {"decision": "undetermined", "route": "human_review", "clauses": {"C-03"}},
    "CLM-SYN-003": {"decision": "undetermined", "route": "fraud_review", "clauses": {"C-01", "C-04"}},
    "CLM-SYN-004": {"decision": "not_covered", "route": "automatic", "clauses": {"C-02"}},
}


def percentile95(values: list[float]) -> float:
    """Nearest-rank p95; appropriate to report explicitly for small samples."""
    ordered = sorted(values)
    index = max(0, (95 * len(ordered) + 99) // 100 - 1)
    return ordered[index]


def check_citations(result: dict[str, Any]) -> dict[str, Any]:
    decision = result["decision"]
    evidences = result["evidence_store"]["evidences"]
    evidence_ids = {item["evidence_id"] for item in evidences}
    clause_ids = {
        item["attributes"].get("clause_id")
        for item in evidences
        if item["source_type"] == "contract"
    }
    missing_evidence = sorted(set(decision["evidence_ids"]) - evidence_ids)
    missing_clauses = sorted(set(decision["contract_clauses"]) - clause_ids)
    return {
        "valid": not missing_evidence and not missing_clauses,
        "missing_evidence_ids": missing_evidence,
        "missing_clause_ids": missing_clauses,
        "evidence_citation_count": len(decision["evidence_ids"]),
        "clause_citation_count": len(decision["contract_clauses"]),
    }


def evaluate_cases() -> tuple[list[dict[str, Any]], dict[str, list[float]]]:
    rows: list[dict[str, Any]] = []
    timings: dict[str, list[float]] = {}
    for claim_id, expected in EXPECTED.items():
        durations: list[float] = []
        result: dict[str, Any] | None = None
        for _ in range(REPETITIONS):
            start = time.perf_counter()
            result = run_claim(CLAIMS, POLICIES, CONTRACT, claim_id=claim_id)
            durations.append((time.perf_counter() - start) * 1000)
        assert result is not None
        timings[claim_id] = durations
        decision = result["decision"]
        citations = check_citations(result)
        actual_clauses = set(decision["contract_clauses"])
        rows.append(
            {
                "claim_id": claim_id,
                "decision": decision["decision"],
                "route": decision["route"],
                "fraud_score": decision["fraud_score"],
                "fraud_signals": decision["fraud_signals"],
                "eligible_amount_eur": decision["eligible_amount_eur"],
                "expected_match": (
                    decision["decision"] == expected["decision"]
                    and decision["route"] == expected["route"]
                    and expected["clauses"].issubset(actual_clauses)
                ),
                "citations": citations,
            }
        )
    return rows, timings


def evaluate_missing_document_perturbation() -> dict[str, Any]:
    """Remove the repair estimate in a temporary copy; leave source data intact."""
    claims = json.loads(CLAIMS.read_text(encoding="utf-8"))
    target = next(item for item in claims if item["claim_id"] == "CLM-SYN-001")
    target["attachments"] = ["../sample-claim/damage-left-side.svg"]
    # The temporary claims file must be under the dataset root because the
    # loader intentionally prevents attachments escaping the data directory.
    with tempfile.TemporaryDirectory(prefix=".eval-", dir=DATASET) as inside_data:
        local_claims = Path(inside_data) / "claims-missing-estimate.json"
        local_claims.write_text(json.dumps(claims), encoding="utf-8")
        result = run_claim(local_claims, POLICIES, CONTRACT, claim_id="CLM-SYN-001")
    decision = result["decision"]
    return {
        "perturbation": "removed_repair_estimate_attachment",
        "claim_id": decision["claim_id"],
        "decision": decision["decision"],
        "route": decision["route"],
        "fraud_signals": decision["fraud_signals"],
        "human_review_case": result.get("human_review_case"),
        "extraction_errors": result.get("extraction_errors", []),
        "handled_safely": decision["route"] == "human_review"
        and decision["decision"] == "undetermined"
        and bool(result.get("human_review_case")),
    }


def summarize_latencies(timings: dict[str, list[float]]) -> dict[str, Any]:
    all_values = [value for group in timings.values() for value in group]
    by_case = {
        claim_id: {
            "n": len(values),
            "mean_ms": round(statistics.mean(values), 3),
            "p95_ms_nearest_rank": round(percentile95(values), 3),
            "max_ms": round(max(values), 3),
        }
        for claim_id, values in timings.items()
    }
    return {
        "measurement": "in_process_pipeline_only; excludes server/network and startup",
        "repetitions_per_case": REPETITIONS,
        "by_case": by_case,
        "overall": {
            "n": len(all_values),
            "mean_ms": round(statistics.mean(all_values), 3),
            "p95_ms_nearest_rank": round(percentile95(all_values), 3),
            "max_ms": round(max(all_values), 3),
        },
    }


def main() -> None:
    rows, timings = evaluate_cases()
    perturbation = evaluate_missing_document_perturbation()
    route_matches = sum(
        row["route"] == EXPECTED[row["claim_id"]]["route"] for row in rows
    )
    output = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "four synthetic reference cases; functional demonstration only",
        "cases": rows,
        "summary": {
            "decision_and_route_matches": sum(row["expected_match"] for row in rows),
            "case_count": len(rows),
            "decision_route_accuracy": round(route_matches / len(rows), 4),
            "valid_citation_decisions": sum(row["citations"]["valid"] for row in rows),
            "citation_decision_count": len(rows),
            "citation_validity_rate": round(sum(row["citations"]["valid"] for row in rows) / len(rows), 4),
            "human_or_fraud_review_rate": round(sum(row["route"] in {"human_review", "fraud_review"} for row in rows) / len(rows), 4),
        },
        "fraud_metrics": {
            "status": "not_computed",
            "reason": "The reference pack does not provide sufficient independent fraud labels for precision, recall, F1, or a confusion matrix.",
        },
        "citation_support_review": {
            "status": "manual_review_required",
            "reason": "Identifier existence is checked automatically; semantic support of each claim by its cited text needs reviewer inspection.",
        },
        "latency": summarize_latencies(timings),
        "perturbation": perturbation,
        "estimated_external_cost_per_case": 0,
        "limitations": [
            "Four synthetic cases are too small for generalization or meaningful fraud-classification metrics.",
            "Extraction field precision/recall is not measured because the pack does not define a separate field-level gold-label protocol.",
            "Image-model metrics are not measured because VehiDE and a trained checkpoint are optional and not present in the repository.",
        ],
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, ensure_ascii=False, indent=2))
    print(f"Saved: {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
