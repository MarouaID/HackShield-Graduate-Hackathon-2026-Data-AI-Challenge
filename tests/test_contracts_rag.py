from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from vericlaim.models import ConsistencyReport, ContractClause, Evidence, EvidenceStore, FraudAssessment
from vericlaim.pipeline import run_claim
from vericlaim.rag_generation import generate_rag_analysis
from vericlaim.schema_validation import ContractValidationError, validate_contract


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CLAIMS = DATA / "synthetic-dataset" / "claims.json"
POLICIES = DATA / "synthetic-dataset" / "policies.json"
CONTRACT = DATA / "synthetic-dataset" / "contracts" / "auto-policy-synthetic.md"


def _store() -> EvidenceStore:
    store = EvidenceStore(
        claim_id="CLM-RAG-001",
        domain="auto",
        evidences=(
            Evidence(
                evidence_id="ev-form-incident-type",
                source_type="form",
                source_ref="claim.json#/incident/type",
                claim="The incident type is collision.",
                confidence=1.0,
                attributes={"incident_type": "collision"},
            ),
        ),
        fraud=FraudAssessment(score=0.12),
        consistency=ConsistencyReport(status="consistent"),
    )
    store.validate()
    return store


class ContractAndRagTests(unittest.TestCase):
    def test_live_pipeline_contains_schema_checked_rag_status(self) -> None:
        result = run_claim(CLAIMS, POLICIES, CONTRACT, claim_id="CLM-SYN-001")
        self.assertEqual(result["rag_analysis"]["status"], "disabled")
        self.assertEqual(result["decision"]["decision"], "covered")
        self.assertNotIn("image_analysis", result)
        self.assertEqual(result["pipeline_trace"]["pdf_extraction"]["status"], "ok")
        self.assertTrue(result["pipeline_trace"]["decision_citations_valid"])

    def test_invalid_decision_contract_is_rejected(self) -> None:
        with self.assertRaises(ContractValidationError):
            validate_contract(
                "decision",
                {
                    "claim_id": "CLM-RAG-001",
                    "decision": "invented",
                },
            )

    def test_valid_ollama_response_is_citation_checked(self) -> None:
        response = {
            "decision_hint": "covered",
            "explanation": "La collision est couverte par C-01.",
            "evidence_ids": ["ev-form-incident-type"],
            "contract_clauses": ["C-01"],
            "confidence": 0.9,
        }
        with patch.dict(os.environ, {"VERICLAIM_OLLAMA_ENABLED": "true"}, clear=False), patch(
            "vericlaim.rag_generation.chat_json", return_value=response
        ):
            result = generate_rag_analysis(
                _store(),
                (ContractClause("C-01", "Collision", "Collision is covered.", "contract#C-01"),),
            )
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.contract_clauses, ("C-01",))

    def test_unknown_ollama_citation_falls_back(self) -> None:
        response = {
            "decision_hint": "covered",
            "explanation": "Unsupported citation.",
            "evidence_ids": ["ev-not-real"],
            "contract_clauses": ["C-01"],
            "confidence": 0.9,
        }
        with patch.dict(os.environ, {"VERICLAIM_OLLAMA_ENABLED": "true"}, clear=False), patch(
            "vericlaim.rag_generation.chat_json", return_value=response
        ):
            result = generate_rag_analysis(
                _store(),
                (ContractClause("C-01", "Collision", "Collision is covered.", "contract#C-01"),),
            )
        self.assertEqual(result.status, "fallback")
        self.assertIn("citation_invalid", result.error or "")


if __name__ == "__main__":
    unittest.main()
