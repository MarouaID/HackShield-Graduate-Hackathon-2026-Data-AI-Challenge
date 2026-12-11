"""Offline checks for the local review dashboard API payloads."""

from __future__ import annotations

import unittest
import base64
import tempfile
from pathlib import Path
from unittest.mock import patch

from vericlaim.web import (
    DATA_ROOT,
    VeriClaimHandler,
    get_case_payload,
    list_case_summaries,
)


ROOT = Path(__file__).resolve().parents[1]
PDF_FIXTURE = ROOT / "tests" / "fixtures" / "repair-estimate.pdf"


class _SubmissionHarness:
    def __init__(self, payload: dict) -> None:
        self.payload = payload
        self.response = None

    def _read_json(self) -> dict:
        return self.payload

    def _json(self, status: int, payload: dict) -> None:
        self.response = (status, payload)

    _public_submission = VeriClaimHandler._public_submission


class DashboardTests(unittest.TestCase):
    def test_case_list_contains_the_four_synthetic_scenarios(self) -> None:
        summaries = list_case_summaries()
        self.assertEqual(
            {item["claim_id"] for item in summaries},
            {"CLM-SYN-001", "CLM-SYN-002", "CLM-SYN-003", "CLM-SYN-004"},
        )

    def test_dashboard_marks_decision_as_not_integrated_and_keeps_reference_separate(self) -> None:
        payload = get_case_payload("CLM-SYN-001")
        self.assertEqual(payload["decision_engine"]["status"], "not_integrated")
        self.assertEqual(payload["benchmark_reference"]["route"], "automatic")
        self.assertEqual(payload["evidence_store_status"], "partial_person_a")
        self.assertNotIn("resolved_path", str(payload))
        self.assertIn("C-01", payload["contract_clause_ids"])
        self.assertIn("C-05", payload["contract_clause_ids"])

    def _submit_synthetic_claim(
        self,
        incident_type: str = "collision",
        incident_date: str = "2026-11-17",
    ) -> dict:
        files = [{
            "filename": "estimate.pdf",
            "content_base64": base64.b64encode(PDF_FIXTURE.read_bytes()).decode(),
        }]
        payload = {
            "incident_date": incident_date,
            "incident_type": incident_type,
            "policy_id": "POL-SYN-AUTO-001",
            "estimated_amount_eur": "1450",
            "description": "Synthetic side impact for the demo.",
            "phone_number": "0000000000",
            "files": files,
        }
        harness = _SubmissionHarness(payload)
        saved = {}
        with tempfile.TemporaryDirectory(dir=DATA_ROOT) as temporary:
            temp_root = Path(temporary)
            with patch("vericlaim.web.UPLOADS_DIR", temp_root), patch(
                "vericlaim.web.LOCAL_STATE_DIR", temp_root / "state"
            ), patch("vericlaim.web.SUBMISSIONS_PATH", temp_root / "state" / "submissions.json"), patch(
                "vericlaim.web._save_submissions",
                side_effect=lambda rows: saved.update(record=rows[0].copy()),
            ):
                VeriClaimHandler._create_submission(harness, {"email": "client@neurax.demo"})
        self.assertIsNotNone(harness.response)
        self.assertEqual(harness.response[0], 201, harness.response)
        return harness._public_submission(saved["record"], client_view=False)

    def test_clean_uploaded_form_and_estimate_are_sent_to_admin_as_part_a_evidence(self) -> None:
        claim = self._submit_synthetic_claim()
        self.assertEqual(claim["status"], "awaiting_human_approval")
        self.assertTrue(claim["review_required"])
        self.assertTrue(any(item["evidence_id"] == "ev-pdf-estimate-amount" for item in claim["evidence_store"]["evidences"]))
        attrs = [item["attributes"] for item in claim["evidence_store"]["evidences"]]
        self.assertTrue(any(item.get("amount_eur") == 1450.0 for item in attrs))
        self.assertTrue(any(item.get("zone") == "aile avant gauche" for item in attrs))
        self.assertIn("fraud", claim["evidence_store"])
        self.assertIn("consistency", claim["evidence_store"])
        self.assertIn("rag_analysis", claim)
        self.assertIn("pipeline_trace", claim)
        self.assertEqual(claim["decision"]["decision"], "covered")
        self.assertEqual(claim["attachments"][0]["filename"], "estimate.pdf")

    def test_non_pdf_upload_is_rejected(self) -> None:
        payload = {
            "incident_date": "2026-11-17",
            "incident_type": "collision",
            "policy_id": "POL-SYN-AUTO-001",
            "estimated_amount_eur": "1450",
            "description": "Synthetic side impact for the demo.",
            "phone_number": "0000000000",
            "files": [{
                "filename": "damage.jpg",
                "content_base64": base64.b64encode(b"synthetic image placeholder").decode(),
            }],
        }
        harness = _SubmissionHarness(payload)
        with tempfile.TemporaryDirectory(dir=DATA_ROOT) as temporary:
            temp_root = Path(temporary)
            with patch("vericlaim.web.UPLOADS_DIR", temp_root), patch(
                "vericlaim.web.LOCAL_STATE_DIR", temp_root / "state"
            ), patch("vericlaim.web.SUBMISSIONS_PATH", temp_root / "state" / "submissions.json"):
                VeriClaimHandler._create_submission(harness, {"email": "client@neurax.demo"})
        self.assertIsNotNone(harness.response)
        self.assertEqual(harness.response[0], 400)
        self.assertIn("Unsupported file type", harness.response[1]["error"])

    def test_unsupported_incident_type_is_safe_human_review_in_portal(self) -> None:
        claim = self._submit_synthetic_claim(incident_type="bris_de_glace")
        self.assertEqual(claim["status"], "needs_human_review")
        self.assertEqual(claim["decision"]["decision"], "undetermined")
        self.assertEqual(claim["decision"]["route"], "human_review")
        self.assertIn("C-03", claim["decision"]["contract_clauses"])
        self.assertFalse(any("citation_invalid" in reason for reason in claim["human_review_reasons"]))


if __name__ == "__main__":
    unittest.main()
