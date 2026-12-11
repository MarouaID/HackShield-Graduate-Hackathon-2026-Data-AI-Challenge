from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from vericlaim.errors import InvalidInputError
from vericlaim.extractors import extract_document
from vericlaim.loader import load_claim
from vericlaim.models import Attachment, ClaimCase, Decision
from vericlaim.pipeline import run_claim
from vericlaim.rag import load_contract, retrieve_clauses


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CLAIMS = DATA / "synthetic-dataset" / "claims.json"
POLICIES = DATA / "synthetic-dataset" / "policies.json"
CONTRACT = DATA / "synthetic-dataset" / "contracts" / "auto-policy-synthetic.md"


class PipelineTests(unittest.TestCase):
    def run_case(self, claim_id: str) -> dict:
        return run_claim(CLAIMS, POLICIES, CONTRACT, claim_id=claim_id)

    def test_four_reference_cases(self) -> None:
        expected = {
            "CLM-SYN-001": ("covered", "automatic", {"C-01", "C-05"}),
            "CLM-SYN-002": ("undetermined", "human_review", {"C-03"}),
            "CLM-SYN-003": ("undetermined", "fraud_review", {"C-01", "C-04"}),
            "CLM-SYN-004": ("not_covered", "automatic", {"C-02"}),
        }
        for claim_id, (decision, route, clauses) in expected.items():
            with self.subTest(claim_id=claim_id):
                result = self.run_case(claim_id)
                output = result["decision"]
                self.assertEqual(output["decision"], decision)
                self.assertEqual(output["route"], route)
                self.assertTrue(clauses.issubset(set(output["contract_clauses"])))
                self.assertTrue(0 <= output["fraud_score"] <= 1)
                if claim_id == "CLM-SYN-003":
                    self.assertIn("date_inconsistency", output["fraud_signals"])
                    self.assertIn("amount_inconsistency", output["fraud_signals"])
                    self.assertEqual(result["human_review_case"]["route"], "fraud_review")
                    self.assertEqual(result["human_review_case"]["priority"], "high")
                if claim_id == "CLM-SYN-004":
                    retrieved_ids = {
                        item["clause_id"] for item in result["retrieval"]["clauses"]
                    }
                    self.assertNotIn("C-01", retrieved_ids)
                if claim_id == "CLM-SYN-002":
                    self.assertEqual(result["human_review_case"]["route"], "human_review")
                    self.assertEqual(result["human_review_case"]["reason"], "repair_document_missing")
                    self.assertEqual(
                        result["human_review_case"]["requested_actions"],
                        ["request_document"],
                    )
                evidence_ids = {
                    item["evidence_id"] for item in result["evidence_store"]["evidences"]
                }
                self.assertTrue(set(output["evidence_ids"]).issubset(evidence_ids))

    def test_sample_claim_is_covered(self) -> None:
        result = run_claim(
            DATA / "sample-claim" / "claim.json",
            None,
            CONTRACT,
        )
        self.assertEqual(result["decision"]["decision"], "covered")
        self.assertEqual(result["decision"]["eligible_amount_eur"], 1550.0)
        self.assertEqual(result["evidence_store"]["consistency"]["status"], "consistent")

    def test_invalid_citation_is_rejected(self) -> None:
        result = self.run_case("CLM-SYN-001")
        store = result["evidence_store"]
        clauses = tuple(
            type("Clause", (), {"clause_id": item["clause_id"]})()
            for item in result["retrieval"]["clauses"]
        )
        decision = Decision(
            claim_id="CLM-SYN-001",
            decision="covered",
            route="automatic",
            fraud_score=0.12,
            fraud_signals=(),
            evidence_ids=("ev-does-not-exist",),
            contract_clauses=("C-01",),
            confidence=0.9,
            eligible_amount_eur=1550.0,
            explanation="invalid test",
        )
        from vericlaim.models import (
            ConsistencyReport,
            Evidence,
            EvidenceStore,
            FraudAssessment,
        )

        evidence_store = EvidenceStore(
            claim_id=store["claim_id"],
            domain=store["domain"],
            evidences=tuple(
                Evidence(
                    evidence_id=item["evidence_id"],
                    source_type=item["source_type"],
                    source_ref=item["source_ref"],
                    claim=item["claim"],
                    confidence=item["confidence"],
                    attributes=item.get("attributes", {}),
                )
                for item in store["evidences"]
            ),
            fraud=FraudAssessment(score=store["fraud"]["score"]),
            consistency=ConsistencyReport(status=store["consistency"]["status"]),
        )
        with self.assertRaisesRegex(ValueError, "citation_invalid"):
            decision.validate(evidence_store, clauses)

    def test_rag_respects_negated_collision(self) -> None:
        clauses = load_contract(CONTRACT)
        result = retrieve_clauses("Engine failure without a collision", clauses)
        retrieved_ids = {clause.clause_id for clause in result.clauses}
        self.assertIn("C-02", retrieved_ids)
        self.assertNotIn("C-01", retrieved_ids)

    def test_invalid_json_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            path.write_text('{"claim_id": ', encoding="utf-8")
            with self.assertRaises(InvalidInputError):
                load_claim(path)

    def test_missing_document_is_observable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            claim_path = Path(directory) / "claim.json"
            claim_path.write_text(
                json.dumps(
                    {
                        "claim_id": "CLM-ERROR-MISSING",
                        "domain": "auto",
                        "policy": {
                            "policy_id": "POL-ERROR",
                            "coverage": "dommages collision",
                            "deductible_eur": 300,
                        },
                        "incident": {
                            "date": "2026-11-17",
                            "type": "collision",
                            "description": "Collision with missing document.",
                            "estimated_amount_eur": 1850,
                        },
                        "attachments": [
                            {"type": "pdf", "path": "missing.pdf"}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            result = run_claim(claim_path, None, CONTRACT)
            self.assertEqual(result["decision"]["route"], "human_review")
            self.assertEqual(result["evidence_store"]["consistency"]["status"], "ambiguous")
            self.assertTrue(result["extraction_errors"])

    def test_empty_document_is_low_quality(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            document_path = Path(directory) / "empty.txt"
            document_path.write_text("", encoding="utf-8")
            claim = ClaimCase(
                claim_id="CLM-ERROR-EMPTY",
                domain="auto",
                policy_id=None,
                incident_date="2026-11-17",
                incident_type="collision",
                description="Collision.",
                estimated_amount_eur=1000,
                attachments=(),
            )
            result = extract_document(
                Attachment(type="pdf", path=document_path),
                claim,
            )
            self.assertEqual(result.status, "low_quality")


if __name__ == "__main__":
    unittest.main()
