from __future__ import annotations

from datetime import date
import re
from pathlib import Path

from .models import Attachment, ClaimCase, Evidence, ExtractionResult


def extract_form(claim: ClaimCase) -> list[Evidence]:
    """Create deterministic evidence from normalized form fields."""
    source_name = claim.source_path.name if claim.source_path else "claim.json"
    description = claim.description.rstrip(".")
    evidences = [
        Evidence(
            evidence_id="ev-form-incident-date",
            source_type="form",
            source_ref=f"{source_name}#/incident/date",
            claim=f"La date du sinistre déclaré est le {claim.incident_date}.",
            confidence=1.0,
            attributes={"incident_date": claim.incident_date},
        ),
        Evidence(
            evidence_id="ev-form-description",
            source_type="form",
            source_ref=f"{source_name}#/incident/description",
            claim=f"La description déclarée est : {description}.",
            confidence=1.0,
            attributes={"description": claim.description},
        ),
        Evidence(
            evidence_id="ev-form-estimated-amount",
            source_type="form",
            source_ref=f"{source_name}#/incident/estimated_amount_eur",
            claim=f"Le montant estimé déclaré est de {claim.estimated_amount_eur:g} EUR.",
            confidence=1.0,
            attributes={"amount_eur": claim.estimated_amount_eur},
        ),
    ]
    if claim.incident_type:
        evidences.append(
            Evidence(
                evidence_id="ev-form-incident-type",
                source_type="form",
                source_ref=f"{source_name}#/incident/type",
                claim=f"Le type déclaré du sinistre est {claim.incident_type}.",
                confidence=1.0,
                attributes={"incident_type": claim.incident_type},
            )
        )
    return evidences


def extract_policy(claim: ClaimCase) -> list[Evidence]:
    if claim.policy is None:
        return []
    coverage = ", ".join(claim.policy.coverage)
    attributes = {
        "policy_id": claim.policy.policy_id,
        "coverage": list(claim.policy.coverage),
        "deductible_eur": claim.policy.deductible_eur,
    }
    if claim.policy.effective_from:
        attributes["effective_from"] = claim.policy.effective_from
    if claim.policy.effective_to:
        attributes["effective_to"] = claim.policy.effective_to
    return [
        Evidence(
            evidence_id="ev-policy-coverage",
            source_type="contract",
            source_ref=f"policy:{claim.policy.policy_id}#coverage",
            claim=f"La police {claim.policy.policy_id} contient les garanties : {coverage}.",
            confidence=1.0,
            attributes=attributes,
        )
    ]


def _read_document(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        try:
            from pypdf import PdfReader  # type: ignore
        except ImportError as exc:
            raise RuntimeError("pypdf is required to read a real PDF") from exc
        reader = PdfReader(str(path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    return path.read_text(encoding="utf-8", errors="replace")


def _amount(text: str) -> float | None:
    match = re.search(
        r"(?:Montant total TTC|repair total|total TTC|amount)\s*:\s*([0-9][0-9 .]*)\s*(?:EUR|€)",
        text,
        flags=re.IGNORECASE,
    )
    if not match:
        return None
    return float(match.group(1).replace(" ", ""))


def _date(text: str) -> str | None:
    match = re.search(r"(?:Date du devis|estimate date|date|date of estimate)\s*:\s*(\d{4}-\d{2}-\d{2})", text, flags=re.IGNORECASE)
    if not match:
        return None
    value = match.group(1)
    date.fromisoformat(value)
    return value


def _zone(text: str) -> str | None:
    match = re.search(r"(?:Repair zone|Zone|zone)\s*:\s*(.+)", text, flags=re.IGNORECASE)
    return match.group(1).strip() if match else None


def extract_document(attachment: Attachment, claim: ClaimCase) -> ExtractionResult:
    """Extract the small set of fields needed by the MVP document modality."""
    if attachment.type != "pdf":
        return ExtractionResult(status="not_supported", error=f"unsupported attachment type: {attachment.type}")
    if not attachment.path.exists():
        return ExtractionResult(status="extraction_failed", error=f"file not found: {attachment.path}")
    try:
        content = _read_document(attachment.path)
    except (OSError, RuntimeError, ValueError) as exc:
        return ExtractionResult(status="extraction_failed", error=str(exc))
    if not content.strip():
        return ExtractionResult(status="low_quality", error="document is empty")

    source_name = attachment.path.name
    evidences: list[Evidence] = []
    amount = _amount(content)
    if amount is not None:
        evidences.append(
            Evidence(
                evidence_id="ev-pdf-estimate-amount",
                source_type="pdf",
                source_ref=f"{source_name}#Montant total TTC",
                claim=f"Le devis de réparation indique un montant de {amount:g} EUR TTC.",
                confidence=0.99,
                attributes={"amount_eur": amount},
            )
        )
    estimate_date = _date(content)
    if estimate_date is not None:
        evidences.append(
            Evidence(
                evidence_id="ev-pdf-estimate-date",
                source_type="pdf",
                source_ref=f"{source_name}#Date du devis",
                claim=f"La date du devis est le {estimate_date}.",
                confidence=0.99,
                attributes={"estimate_date": estimate_date},
            )
        )
    zone = _zone(content)
    if zone:
        evidences.append(
            Evidence(
                evidence_id="ev-pdf-estimate-zone",
                source_type="pdf",
                source_ref=f"{source_name}#Zone",
                claim=f"Le devis mentionne la zone suivante : {zone}.",
                confidence=0.95,
                attributes={"zone": zone},
            )
        )
    if not evidences:
        return ExtractionResult(status="extraction_failed", error="no supported fields found in document")
    return ExtractionResult(status="ok", evidences=tuple(evidences))
