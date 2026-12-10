"""Load synthetic claim cases and extract form/document evidence.

This module intentionally returns the extraction part of an EvidenceStore.
The fraud and consistency modules must add their results before the complete
EvidenceStore is validated against contracts/evidence-store.schema.json.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict
from pathlib import Path
from typing import Any

from ..models import Evidence


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DATA_ROOT = REPOSITORY_ROOT / "data"
CLAIMS_PATH = DATA_ROOT / "synthetic-dataset" / "claims.json"


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_claims(path: Path = CLAIMS_PATH) -> list[dict[str, Any]]:
    """Load either the four-case list or the single sample-claim object."""
    payload = _read_json(path)
    if isinstance(payload, dict) and isinstance(payload.get("claim_id"), str):
        return [payload]
    if not isinstance(payload, list) or not all(isinstance(row, dict) for row in payload):
        raise ValueError(f"Expected a claim object or a list of claim objects in {path}")
    return payload


def find_claim(claim_id: str, claims_path: Path = CLAIMS_PATH) -> dict[str, Any]:
    """Return one claim by ID or raise a clear error if it is absent."""
    for claim in load_claims(claims_path):
        if claim.get("claim_id") == claim_id:
            return claim
    raise KeyError(f"Claim not found: {claim_id}")


def _evidence(
    evidence_id: str,
    source_type: str,
    source_ref: str,
    claim_text: str,
    confidence: float,
    attributes: dict[str, Any],
) -> Evidence:
    return Evidence(
        evidence_id=evidence_id,
        source_type=source_type,
        source_ref=source_ref,
        claim=claim_text,
        confidence=confidence,
        attributes=attributes,
    )


def extract_form_evidence(claim: dict[str, Any]) -> list[Evidence]:
    """Convert structured claim fields into EvidenceStore evidence records."""
    claim_id = str(claim.get("claim_id", "unknown"))
    incident = claim.get("incident") or {}
    if not isinstance(incident, dict):
        incident = {}

    evidences: list[Evidence] = []
    fields = (
        ("date", "incident-date", "incident_date"),
        ("type", "incident-type", "incident_type"),
        ("description", "incident-description", "incident_description"),
    )
    for field_name, id_suffix, attribute_name in fields:
        value = incident.get(field_name)
        if value is None or value == "":
            continue
        evidences.append(
            _evidence(
                evidence_id=f"ev-form-{id_suffix}",
                source_type="form",
                source_ref=f"claims.json#{claim_id}/incident/{field_name}",
                claim_text=f"The claim form reports {field_name.replace('_', ' ')}: {value}.",
                confidence=1.0,
                attributes={attribute_name: value},
            )
        )

    amount = claim.get("estimated_amount_eur")
    if amount is None:
        amount = incident.get("estimated_amount_eur")
    if isinstance(amount, (int, float)):
        evidences.append(
            _evidence(
                evidence_id="ev-form-estimated-amount",
                source_type="form",
                source_ref=f"claims.json#{claim_id}/estimated_amount_eur",
                claim_text=f"The claim form reports an estimated amount of {amount:g} EUR.",
                confidence=1.0,
                attributes={"estimated_amount_eur": amount},
            )
        )

    attachments = claim.get("attachments", [])
    has_estimate = any(
        isinstance(path, str)
        and Path(path).suffix.lower() in {".txt", ".pdf"}
        or isinstance(path, dict)
        and isinstance(path.get("path"), str)
        and Path(path["path"]).suffix.lower() in {".txt", ".pdf"}
        for path in attachments
    )
    if not has_estimate:
        evidences.append(
            _evidence(
                evidence_id="ev-form-repair-estimate-missing",
                source_type="form",
                source_ref=f"claims.json#{claim_id}/attachments",
                claim_text="No repair estimate document is listed among the claim attachments.",
                confidence=1.0,
                attributes={"repair_estimate_attached": False},
            )
        )

    return evidences


def _resolve_attachment(relative_path: str, claim_root: Path) -> Path:
    """Resolve an attachment while preventing paths from leaving data/."""
    resolved = (claim_root / relative_path).resolve()
    try:
        resolved.relative_to(DATA_ROOT.resolve())
    except ValueError as exc:
        raise ValueError(f"Attachment path escapes data/: {relative_path}") from exc
    return resolved


def _read_document_text(path: Path) -> str:
    """Read the supplied text stand-in or extract selectable text from a PDF."""
    if path.suffix.lower() == ".txt":
        return path.read_text(encoding="utf-8")
    if path.suffix.lower() != ".pdf":
        raise ValueError(f"Unsupported estimate document: {path.name}")

    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError(
            "Reading PDF attachments requires pypdf. Install it with: pip install pypdf"
        ) from exc

    text = "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages).strip()
    if not text:
        raise ValueError(
            "The PDF contains no selectable text; OCR is required for scanned documents."
        )
    return text


def _attachment_path(item: Any) -> str | None:
    """Accept both string paths in claims.json and typed Attachment objects."""
    if isinstance(item, str):
        return item
    if isinstance(item, dict) and isinstance(item.get("path"), str):
        return item["path"]
    return None


def extract_estimate_evidence(
    claim: dict[str, Any],
    claims_path: Path = CLAIMS_PATH,
) -> list[Evidence]:
    """Read attached .txt or text-based PDF estimates and extract key fields."""
    claim_id = str(claim.get("claim_id", "unknown"))
    attachments = claim.get("attachments", [])
    if not isinstance(attachments, list):
        return []

    claim_root = claims_path.resolve().parent
    evidences: list[Evidence] = []
    for attachment in attachments:
        relative_path = _attachment_path(attachment)
        if relative_path is None:
            continue
        if Path(relative_path).suffix.lower() not in {".txt", ".pdf"}:
            continue

        path = _resolve_attachment(relative_path, claim_root)
        if not path.is_file():
            continue
        text = _read_document_text(path)
        source = f"{relative_path}"

        amount_match = re.search(
            r"(?:Montant total TTC|Repair total|Total amount):\s*([\d.,]+)\s*(?:EUR|€)",
            text,
            re.I,
        )
        if amount_match:
            amount = float(amount_match.group(1).replace(",", "."))
            evidences.append(
                _evidence(
                    evidence_id="ev-pdf-estimate-amount",
                    source_type="pdf",
                    source_ref=f"{source}#Montant total TTC",
                    claim_text=f"The attached repair estimate states {amount:g} EUR TTC.",
                    confidence=0.99,
                    attributes={"repair_estimate_amount_eur": amount},
                )
            )

        date_match = re.search(
            r"(?:Date du devis|Estimate date):\s*(\d{4}-\d{2}-\d{2})", text, re.I
        )
        if date_match:
            estimate_date = date_match.group(1)
            evidences.append(
                _evidence(
                    evidence_id="ev-pdf-estimate-date",
                    source_type="pdf",
                    source_ref=f"{source}#Date du devis",
                    claim_text=f"The attached repair estimate is dated {estimate_date}.",
                    confidence=0.99,
                    attributes={"estimate_date": estimate_date},
                )
            )

        zone_match = re.search(r"(?:Zone|Repair zone):\s*(.+)", text, re.I)
        if zone_match:
            zone = zone_match.group(1).strip()
            evidences.append(
                _evidence(
                    evidence_id="ev-pdf-estimate-damage-zone",
                    source_type="pdf",
                    source_ref=f"{source}#Zone",
                    claim_text=f"The attached repair estimate lists the repair zone: {zone}.",
                    confidence=0.99,
                    attributes={"repair_zone": zone},
                )
            )

    return evidences


def extract_claim_evidence(
    claim_id: str,
    claims_path: Path = CLAIMS_PATH,
) -> dict[str, Any]:
    """Return claim metadata and evidence extracted from form and estimate."""
    claim = find_claim(claim_id, claims_path)
    evidence = extract_form_evidence(claim)
    evidence.extend(extract_estimate_evidence(claim, claims_path))
    return {
        "claim_id": claim_id,
        "domain": "auto",
        "evidences": evidence,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Extract form and repair-estimate evidence for one synthetic claim."
    )
    parser.add_argument("claim_id", help="For example: CLM-SYN-001")
    args = parser.parse_args()
    print(
        json.dumps(
            extract_claim_evidence(args.claim_id),
            indent=2,
            ensure_ascii=False,
            default=asdict,
        )
    )
