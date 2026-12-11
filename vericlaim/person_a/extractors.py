"""Load synthetic claim cases and extract form/document evidence.

This module intentionally returns the extraction part of an EvidenceStore.
The fraud and consistency modules must add their results before the complete
EvidenceStore is validated against contracts/evidence-store.schema.json.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import asdict
from pathlib import Path
from typing import Any

from ..models import Evidence


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DATA_ROOT = REPOSITORY_ROOT / "data"
CLAIMS_PATH = DATA_ROOT / "synthetic-dataset" / "claims.json"

# Extractors may use precise local names internally. EvidenceStore uses the
# shared project vocabulary shown in data/sample-claim/expected-evidence-store.json.
EVIDENCE_ATTRIBUTE_ALIASES = {
    "estimated_amount_eur": "amount_eur",
    "repair_estimate_amount_eur": "amount_eur",
    "repair_zone": "zone",
}


def normalize_evidence_attributes(attributes: dict[str, Any]) -> dict[str, Any]:
    """Translate extractor-specific attribute names to the shared contract names."""
    return {
        EVIDENCE_ATTRIBUTE_ALIASES.get(name, name): value
        for name, value in attributes.items()
    }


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
        attributes=normalize_evidence_attributes(attributes),
    )


def extract_form_evidence(claim: dict[str, Any]) -> list[Evidence]:
    """Convert structured claim fields into EvidenceStore evidence records."""
    claim_id = str(claim.get("claim_id", "unknown"))
    incident = claim.get("incident") or {}
    form_source = str(claim.get("_source_ref", "claims.json"))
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
                source_ref=f"{form_source}#{claim_id}/incident/{field_name}",
                claim_text=f"The claim form reports {field_name.replace('_', ' ')}: {value}.",
                confidence=1.0,
                attributes={attribute_name: value},
            )
        )

    amount = claim.get("estimated_amount_eur")
    if amount is None:
        amount = incident.get("estimated_amount_eur")
    if isinstance(amount, (int, float)) and not isinstance(amount, bool) and math.isfinite(amount):
        evidences.append(
            _evidence(
                evidence_id="ev-form-estimated-amount",
                source_type="form",
                source_ref=f"{form_source}#{claim_id}/estimated_amount_eur",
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
                source_ref=f"{form_source}#{claim_id}/attachments",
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
            if not math.isfinite(amount):
                continue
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


def extract_image_evidence(
    claim_id: str,
    claims_path: Path = CLAIMS_PATH,
    model_path: Path | None = None,
    confidence_threshold: float = 0.25,
) -> dict[str, Any]:
    """Run an optional local Ultralytics damage model on image attachments.

    This function never treats an SVG description or dataset annotation as a
    model prediction. Without a trained checkpoint it reports that vision was
    skipped, leaving the rest of the claim usable.
    """
    claim = find_claim(claim_id, claims_path)
    image_items = []
    unsupported_images = []
    for item in claim.get("attachments", []):
        relative_path = _attachment_path(item)
        if not relative_path:
            continue
        if Path(relative_path).suffix.lower() == ".svg":
            unsupported_images.append(relative_path)
            continue
        if Path(relative_path).suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            continue
        image_items.append((relative_path, _resolve_attachment(relative_path, claims_path.resolve().parent)))

    if not image_items:
        if unsupported_images:
            return {
                "status": "unsupported_image_format",
                "evidences": [],
                "errors": [
                    "SVG demo illustrations are not analyzed by the photo model: "
                    + ", ".join(unsupported_images)
                ],
            }
        return {"status": "no_supported_images", "evidences": [], "errors": []}
    if model_path is None or not model_path.is_file():
        return {
            "status": "model_unavailable",
            "evidences": [],
            "errors": ["No local trained image checkpoint was provided; image analysis was skipped."],
        }

    try:
        from ultralytics import YOLO
    except ImportError:
        return {
            "status": "model_unavailable",
            "evidences": [],
            "errors": ["Image analysis requires the optional vision dependencies; install requirements-vision.txt."],
        }

    model = YOLO(str(model_path))
    evidences: list[Evidence] = []
    errors: list[str] = []
    for image_index, (relative_path, path) in enumerate(image_items, start=1):
        try:
            predictions = model.predict(
                source=str(path), conf=confidence_threshold, verbose=False
            )
            result = predictions[0]
            boxes = getattr(result, "boxes", None)
            if boxes is None or len(boxes) == 0:
                continue
            for detection_index, box in enumerate(boxes, start=1):
                class_index = int(box.cls.item())
                label = result.names.get(class_index, str(class_index))
                score = float(box.conf.item())
                coords = [round(float(v), 2) for v in box.xyxy[0].tolist()]
                evidence_id = f"ev-image-{image_index}-{detection_index}"
                evidences.append(
                    _evidence(
                        evidence_id=evidence_id,
                        source_type="image",
                        source_ref=relative_path,
                        claim_text=f"The image model detected {label} with confidence {score:.2f}.",
                        confidence=max(0.0, min(1.0, score)),
                        attributes={
                            "damage_label": str(label),
                            "bounding_box_xyxy": coords,
                            "model": Path(model_path).name,
                        },
                    )
                )
        except (OSError, RuntimeError, ValueError, IndexError) as exc:
            errors.append(f"{relative_path}: {exc}")

    status = "extracted" if evidences else ("extraction_failed" if errors else "no_damage_detected")
    return {"status": status, "evidences": evidences, "errors": errors}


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
