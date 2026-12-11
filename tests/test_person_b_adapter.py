from __future__ import annotations

import unittest

from vericlaim.models import Evidence
from vericlaim.person_a.extractors import extract_claim_evidence
from vericlaim.person_b.adapter import normalize_evidence, normalize_evidences


class PersonBAdapterTests(unittest.TestCase):
    def test_source_specific_names_are_normalized(self) -> None:
        evidence = Evidence(
            evidence_id="ev-pdf-estimate-amount",
            source_type="pdf",
            source_ref="repair-estimate.txt#Montant total TTC",
            claim="The repair estimate states 1850 EUR.",
            confidence=0.99,
            attributes={
                "repair_estimate_amount_eur": 1850,
                "repair_zone": "front-left door",
            },
        )
        normalized = normalize_evidence(evidence)
        self.assertEqual(normalized.attributes["amount_eur"], 1850)
        self.assertEqual(normalized.attributes["zone"], "front-left door")
        self.assertNotIn("repair_estimate_amount_eur", normalized.attributes)
        self.assertNotIn("repair_zone", normalized.attributes)

    def test_legacy_description_and_coverage_are_normalized(self) -> None:
        evidence = Evidence(
            evidence_id="ev-form-description",
            source_type="form",
            source_ref="claim.json#/description",
            claim="The claim description is a collision.",
            confidence=1.0,
            attributes={"description": "Collision.", "coverage": "collision_damage"},
        )
        normalized = normalize_evidence(evidence)
        self.assertEqual(normalized.attributes["incident_description"], "Collision.")
        self.assertEqual(normalized.attributes["coverage"], ["collision_damage"])
        self.assertNotIn("description", normalized.attributes)

    def test_person_a_output_can_cross_the_shared_boundary(self) -> None:
        payload = extract_claim_evidence("CLM-SYN-001")
        normalized = normalize_evidences(payload["evidences"])
        amount_evidence = next(
            item for item in normalized if item.evidence_id == "ev-pdf-estimate-amount"
        )
        self.assertEqual(amount_evidence.attributes["amount_eur"], 1850.0)


if __name__ == "__main__":
    unittest.main()
