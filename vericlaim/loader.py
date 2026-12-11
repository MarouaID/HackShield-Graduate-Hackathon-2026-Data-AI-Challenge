from __future__ import annotations

from datetime import date
import json
import math
from pathlib import Path
import re
from typing import Any

from .errors import InvalidInputError
from .models import Attachment, ClaimCase, Policy


def _read_json(path: Path) -> Any:
    if not path.exists():
        raise InvalidInputError(f"file not found: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise InvalidInputError(f"invalid JSON: {path}: {exc}") from exc


def _normalise_coverage(value: Any) -> tuple[str, ...]:
    values = value if isinstance(value, list) else [value]
    result: list[str] = []
    for item in values:
        text = str(item).strip()
        lowered = text.lower()
        if "collision" in lowered or "dommages" in lowered and "collision" in lowered:
            result.append("collision_damage")
        else:
            result.append(text)
    return tuple(dict.fromkeys(result))


def _policy_from_dict(raw: dict[str, Any], fallback_id: str | None = None) -> Policy:
    policy_id = str(raw.get("policy_id") or fallback_id or "")
    if not policy_id:
        raise InvalidInputError("policy_id is missing")
    deductible = raw.get("deductible_eur", 0)
    try:
        deductible_value = float(deductible)
    except (TypeError, ValueError) as exc:
        raise InvalidInputError(f"invalid deductible for {policy_id}") from exc
    if not math.isfinite(deductible_value) or deductible_value < 0:
        raise InvalidInputError(f"deductible must be a finite non-negative amount for {policy_id}")
    effective_from = str(raw.get("effective_from", ""))
    effective_to = str(raw.get("effective_to", ""))
    try:
        if effective_from:
            date.fromisoformat(effective_from)
        if effective_to:
            date.fromisoformat(effective_to)
        if effective_from and effective_to and effective_from > effective_to:
            raise ValueError("effective_from is after effective_to")
    except ValueError as exc:
        raise InvalidInputError(f"invalid policy effective period for {policy_id}") from exc
    return Policy(
        policy_id=policy_id,
        product=str(raw.get("product", "synthetic")),
        effective_from=effective_from,
        effective_to=effective_to,
        coverage=_normalise_coverage(raw.get("coverage", [])),
        deductible_eur=deductible_value,
    )


def load_policies(path: str | Path) -> dict[str, Policy]:
    policy_path = Path(path).resolve()
    raw = _read_json(policy_path)
    records = raw if isinstance(raw, list) else [raw]
    result: dict[str, Policy] = {}
    for record in records:
        if not isinstance(record, dict):
            raise InvalidInputError("each policy must be an object")
        policy = _policy_from_dict(record)
        result[policy.policy_id] = policy
    return result


def _infer_attachment_type(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".svg" or suffix in {".png", ".jpg", ".jpeg", ".webp"}:
        return "image"
    if suffix in {".pdf", ".txt"}:
        return "pdf"
    if suffix in {".wav", ".mp3", ".m4a"}:
        return "audio"
    raise InvalidInputError(f"unsupported attachment extension: {suffix or '(none)'}")


def _normalise_attachments(raw: Any, base_dir: Path) -> tuple[Attachment, ...]:
    if not isinstance(raw, list):
        raise InvalidInputError("attachments must be a list")
    attachments: list[Attachment] = []
    for item in raw:
        if isinstance(item, dict):
            raw_path = item.get("path")
            attachment_type = str(item.get("type") or "")
        else:
            raw_path = item
            attachment_type = ""
        if not raw_path:
            raise InvalidInputError("attachment path is missing")
        path = Path(str(raw_path))
        if not path.is_absolute():
            path = (base_dir / path).resolve()
        inferred_type = _infer_attachment_type(path)
        if attachment_type and attachment_type != inferred_type:
            raise InvalidInputError(
                f"attachment type {attachment_type!r} does not match file extension {path.suffix!r}"
            )
        attachments.append(
            Attachment(
                type=inferred_type,
                path=path,
            )
        )
    return tuple(attachments)


def _infer_incident_type(description: str) -> str | None:
    text = description.lower()
    if any(word in text for word in ("mechanical", "mécanique", "engine", "moteur")):
        return "mechanical_failure"
    if any(word in text for word in ("collision", "impact", "choc", "accident")):
        return "collision"
    return None


def _pick_record(raw: Any, claim_id: str | None) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, list):
        raise InvalidInputError("claim JSON must be an object or a list")
    if claim_id is None:
        if len(raw) != 1:
            raise InvalidInputError("claim_id is required when the JSON contains several claims")
        record = raw[0]
    else:
        matches = [item for item in raw if item.get("claim_id") == claim_id]
        if not matches:
            raise InvalidInputError(f"claim_id not found: {claim_id}")
        record = matches[0]
    if not isinstance(record, dict):
        raise InvalidInputError("claim must be an object")
    return record


def load_claim(
    path: str | Path,
    policy_path: str | Path | None = None,
    claim_id: str | None = None,
) -> ClaimCase:
    claim_path = Path(path).resolve()
    raw = _pick_record(_read_json(claim_path), claim_id)
    incident = raw.get("incident") or {}
    if not isinstance(incident, dict):
        raise InvalidInputError("incident must be an object")

    resolved_policy: Policy | None = None
    nested_policy = raw.get("policy")
    if isinstance(nested_policy, dict):
        resolved_policy = _policy_from_dict(nested_policy)
    elif policy_path is not None:
        policy_id = raw.get("policy_id")
        policies = load_policies(policy_path)
        if policy_id not in policies:
            raise InvalidInputError(f"policy_id not found: {policy_id}")
        resolved_policy = policies[policy_id]

    policy_id = str(raw.get("policy_id") or (resolved_policy.policy_id if resolved_policy else "")) or None
    description = str(incident.get("description", "")).strip()
    incident_type = incident.get("type") or _infer_incident_type(description)
    amount = incident.get("estimated_amount_eur", raw.get("estimated_amount_eur"))
    try:
        amount_value = float(amount)
    except (TypeError, ValueError) as exc:
        raise InvalidInputError("estimated_amount_eur must be numeric") from exc
    if not math.isfinite(amount_value) or amount_value < 0:
        raise InvalidInputError("estimated_amount_eur must be finite and non-negative")

    claim_identifier = str(raw.get("claim_id", "")).strip()
    if not claim_identifier:
        raise InvalidInputError("claim_id is required")
    if str(raw.get("domain", "auto")) != "auto":
        raise InvalidInputError("domain must be auto")
    if not description:
        raise InvalidInputError("incident description is required")

    incident_date = str(incident.get("date", ""))
    try:
        date.fromisoformat(incident_date)
    except ValueError as exc:
        raise InvalidInputError(f"invalid incident date: {incident_date}") from exc

    return ClaimCase(
        claim_id=claim_identifier,
        domain=str(raw.get("domain", "auto")),
        policy_id=policy_id,
        incident_date=incident_date,
        incident_type=str(incident_type) if incident_type else None,
        description=description,
        estimated_amount_eur=amount_value,
        attachments=_normalise_attachments(raw.get("attachments", []), claim_path.parent),
        policy=resolved_policy,
        source_path=claim_path,
    )
