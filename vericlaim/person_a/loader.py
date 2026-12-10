"""Person A: load and validate a synthetic ClaimCase and its Policy."""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

from .extractors import CLAIMS_PATH, DATA_ROOT, extract_claim_evidence, extract_image_evidence


POLICIES_PATH = DATA_ROOT / "synthetic-dataset" / "policies.json"
ATTACHMENT_TYPES = {"image", "pdf", "audio", "form", "contract"}
EXTENSIONS_BY_TYPE = {
    "image": {".svg", ".png", ".jpg", ".jpeg", ".webp"},
    # The starter pack deliberately uses a readable .txt file as a PDF stand-in.
    "pdf": {".pdf", ".txt"},
    "audio": {".wav", ".mp3", ".m4a"},
    "form": {".json"},
    "contract": {".md", ".txt", ".pdf"},
}


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"Input file does not exist: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Input file is not valid JSON: {path}: {exc}") from exc


def _records(payload: Any, label: str) -> list[dict[str, Any]]:
    if isinstance(payload, dict) and isinstance(payload.get("claim_id"), str):
        return [payload]
    if isinstance(payload, list) and all(isinstance(row, dict) for row in payload):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("policy_id"), str):
        return [payload]
    raise ValueError(f"{label} must be a JSON object or a list of objects.")


def _infer_attachment_type(path: str) -> str | None:
    suffix = Path(path).suffix.lower()
    for kind, extensions in EXTENSIONS_BY_TYPE.items():
        if suffix in extensions:
            return kind
    return None


def normalize_claim(raw: dict[str, Any]) -> dict[str, Any]:
    """Map both the four-case pack and sample-claim format to ClaimCase."""
    incident = raw.get("incident")
    if not isinstance(incident, dict):
        incident = {}

    embedded_policy = raw.get("policy")
    if not isinstance(embedded_policy, dict):
        embedded_policy = {}

    attachments: list[dict[str, Any]] = []
    raw_attachments = raw.get("attachments")
    if isinstance(raw_attachments, list):
        for attachment in raw_attachments:
            if isinstance(attachment, str):
                kind = _infer_attachment_type(attachment)
                attachments.append({"type": kind, "path": attachment})
            elif isinstance(attachment, dict):
                attachments.append(
                    {"type": attachment.get("type"), "path": attachment.get("path")}
                )
            else:
                attachments.append({"type": None, "path": None})

    amount = raw.get("estimated_amount_eur")
    if amount is None:
        amount = incident.get("estimated_amount_eur")

    policy_id = raw.get("policy_id") or embedded_policy.get("policy_id")
    return {
        "claim_id": raw.get("claim_id"),
        "domain": "auto",
        "policy_id": policy_id,
        "incident": incident,
        "estimated_amount_eur": amount,
        "attachments": attachments,
    }


def _parse_iso_date(value: Any, field_name: str, errors: list[str]) -> date | None:
    if not isinstance(value, str):
        errors.append(f"{field_name} must be an ISO date string (YYYY-MM-DD).")
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        errors.append(f"{field_name} is not a valid ISO date: {value!r}.")
        return None
    if parsed.isoformat() != value:
        errors.append(f"{field_name} must use YYYY-MM-DD format.")
        return None
    return parsed


def _load_claim(raw_claims: Any, claim_id: str) -> dict[str, Any]:
    claims = _records(raw_claims, "Claims")
    for claim in claims:
        if claim.get("claim_id") == claim_id:
            return claim
    raise ValueError(f"Claim not found: {claim_id}")


def _load_policy(
    raw_policies: Any, policy_id: str, embedded_policy: Any
) -> dict[str, Any] | None:
    if isinstance(raw_policies, (list, dict)):
        try:
            for policy in _records(raw_policies, "Policies"):
                if policy.get("policy_id") == policy_id:
                    return policy
        except ValueError:
            pass

    if isinstance(embedded_policy, dict) and embedded_policy.get("policy_id") == policy_id:
        policy = dict(embedded_policy)
        coverage = policy.get("coverage")
        if isinstance(coverage, str):
            policy["coverage"] = [coverage]
        return policy
    return None


def validate_bundle(
    raw_claim: dict[str, Any],
    policy: dict[str, Any] | None,
    claims_path: Path = CLAIMS_PATH,
) -> dict[str, Any]:
    """Validate the ClaimCase/Policy contract and resolve listed attachments."""
    case = normalize_claim(raw_claim)
    errors: list[str] = []
    warnings: list[str] = []
    resolved_attachments: list[dict[str, Any]] = []

    if not isinstance(case["claim_id"], str) or not case["claim_id"].strip():
        errors.append("claim_id is required and must be a non-empty string.")
    if not isinstance(case["policy_id"], str) or not case["policy_id"].strip():
        errors.append("policy_id is required and must be a non-empty string.")

    incident = case["incident"]
    incident_date = _parse_iso_date(incident.get("date"), "incident.date", errors)
    if not isinstance(incident.get("description"), str) or not incident["description"].strip():
        errors.append("incident.description is required.")

    amount = case["estimated_amount_eur"]
    if (
        isinstance(amount, bool)
        or not isinstance(amount, (int, float))
        or not math.isfinite(amount)
        or amount <= 0
    ):
        errors.append("estimated_amount_eur must be a positive number.")

    if not case["attachments"]:
        errors.append("attachments must contain at least one attachment.")

    data_root = DATA_ROOT.resolve()
    claims_root = claims_path.resolve().parent
    for index, attachment in enumerate(case["attachments"]):
        kind, relative_path = attachment.get("type"), attachment.get("path")
        item = {"index": index, "type": kind, "path": relative_path}
        if kind not in ATTACHMENT_TYPES:
            item["status"] = "invalid"
            item["error"] = f"Unsupported or unknown attachment type: {kind!r}."
            errors.append(item["error"])
            resolved_attachments.append(item)
            continue
        if not isinstance(relative_path, str) or not relative_path.strip():
            item["status"] = "invalid"
            item["error"] = "Attachment path is required."
            errors.append(item["error"])
            resolved_attachments.append(item)
            continue

        path = (claims_root / relative_path).resolve()
        try:
            path.relative_to(data_root)
        except ValueError:
            item["status"] = "invalid"
            item["error"] = "Attachment path escapes the data directory."
            errors.append(item["error"])
            resolved_attachments.append(item)
            continue

        if path.suffix.lower() not in EXTENSIONS_BY_TYPE.get(kind, set()):
            item["status"] = "invalid"
            item["error"] = f"File extension is not valid for attachment type {kind!r}."
            errors.append(item["error"])
        elif not path.is_file():
            item["status"] = "missing"
            item["error"] = "Attachment file does not exist."
            errors.append(item["error"])
        else:
            item["status"] = "present"
            item["resolved_path"] = str(path)
        resolved_attachments.append(item)

    if policy is None:
        errors.append(f"Policy not found: {case['policy_id']}.")
    else:
        if policy.get("policy_id") != case["policy_id"]:
            errors.append("Loaded policy_id does not match the claim.")
        coverage = policy.get("coverage")
        if not isinstance(coverage, (list, str)) or not coverage:
            errors.append("Policy coverage is required.")
        deductible = policy.get("deductible_eur")
        if (
            isinstance(deductible, bool)
            or not isinstance(deductible, (int, float))
            or deductible < 0
        ):
            errors.append("Policy deductible_eur must be a number greater than or equal to 0.")

        start_value, end_value = policy.get("effective_from"), policy.get("effective_to")
        if start_value is None or end_value is None:
            warnings.append(
                "Policy effective dates are absent; coverage cannot be confirmed from this sample policy."
            )
        else:
            start = _parse_iso_date(start_value, "policy.effective_from", errors)
            end = _parse_iso_date(end_value, "policy.effective_to", errors)
            if start and end and start > end:
                errors.append("Policy effective_from must not be later than effective_to.")
            if start and end and incident_date and not (start <= incident_date <= end):
                warnings.append("Incident date is outside the policy effective period.")

    if errors:
        status = "invalid_input"
    elif warnings:
        status = "validated_with_warnings"
    else:
        status = "validated"

    return {
        "status": status,
        "claim_case": case,
        "policy": policy,
        "resolved_attachments": resolved_attachments,
        "errors": errors,
        "warnings": warnings,
    }


def load_and_extract(
    claim_id: str,
    claims_path: Path = CLAIMS_PATH,
    policies_path: Path = POLICIES_PATH,
    image_model: Path | None = None,
) -> dict[str, Any]:
    """Load one claim and policy, validate them, and extract form/document evidence."""
    raw_claim = _load_claim(read_json(claims_path), claim_id)
    raw_policy = _load_policy(
        read_json(policies_path),
        str(raw_claim.get("policy_id") or (raw_claim.get("policy") or {}).get("policy_id")),
        raw_claim.get("policy"),
    )
    validation = validate_bundle(raw_claim, raw_policy, claims_path)

    result: dict[str, Any] = {"validation": validation}
    if validation["status"] != "invalid_input":
        try:
            result["extraction"] = extract_claim_evidence(claim_id, claims_path)
            result["image_analysis"] = extract_image_evidence(
                claim_id, claims_path, image_model
            )
            result["extraction"]["evidences"].extend(
                result["image_analysis"]["evidences"]
            )
        except (OSError, RuntimeError, ValueError) as exc:
            result["extraction_error"] = {
                "status": "extraction_failed",
                "source_ref": f"claim:{claim_id}/attachments",
                "message": str(exc),
            }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Load, validate, and extract evidence for one synthetic claim."
    )
    parser.add_argument("claim_id", help="For example: CLM-SYN-001")
    parser.add_argument("--claims", type=Path, default=CLAIMS_PATH)
    parser.add_argument("--policies", type=Path, default=POLICIES_PATH)
    parser.add_argument(
        "--image-model",
        type=Path,
        help="Optional local trained YOLO checkpoint (for example best.pt).",
    )
    args = parser.parse_args()

    try:
        result = load_and_extract(args.claim_id, args.claims, args.policies, args.image_model)
    except (ValueError, KeyError) as exc:
        result = {"validation": {"status": "invalid_input", "errors": [str(exc)]}}
    print(json.dumps(result, indent=2, ensure_ascii=False, default=asdict))
    successful = result["validation"]["status"] in {"validated", "validated_with_warnings"}
    return 0 if successful and "extraction_error" not in result else 2


if __name__ == "__main__":
    raise SystemExit(main())
