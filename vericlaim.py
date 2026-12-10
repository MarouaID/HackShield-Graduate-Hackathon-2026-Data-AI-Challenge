"""Small, dependency-free input validator for the VeriClaim prototype."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


ALLOWED_EXTENSIONS = {
    "image": {".svg", ".png", ".jpg", ".jpeg"},
    # The supplied synthetic sample uses a readable .txt file as a PDF stand-in.
    "pdf": {".pdf", ".txt"},
    "audio": {".wav", ".mp3", ".m4a"},
}


def is_within(path: Path, root: Path) -> bool:
    """Return True only when path resolves inside root."""
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def validate_claim(claim_path: Path, data_root: Path) -> dict[str, Any]:
    """Load a claim JSON file and validate its required fields and attachments."""
    result: dict[str, Any] = {
        "claim_id": None,
        "status": "invalid_input",
        "errors": [],
        "attachments": [],
    }

    try:
        claim = json.loads(claim_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        result["errors"].append(f"Claim file not found: {claim_path}")
        return result
    except (OSError, json.JSONDecodeError) as exc:
        result["errors"].append(f"Cannot read valid JSON: {exc}")
        return result

    if not isinstance(claim, dict):
        result["errors"].append("The claim JSON must contain an object.")
        return result

    result["claim_id"] = claim.get("claim_id")
    if not isinstance(claim.get("claim_id"), str) or not claim["claim_id"].strip():
        result["errors"].append("Missing or invalid field: claim_id.")
    if claim.get("domain") != "auto":
        result["errors"].append("Field domain must be 'auto'.")

    incident = claim.get("incident")
    if not isinstance(incident, dict):
        result["errors"].append("Missing or invalid object: incident.")
    else:
        for field in ("date", "description"):
            if not isinstance(incident.get(field), str) or not incident[field].strip():
                result["errors"].append(f"Missing or invalid incident field: {field}.")

    attachments = claim.get("attachments")
    if not isinstance(attachments, list) or not attachments:
        result["errors"].append("Field attachments must be a non-empty list.")
        attachments = []

    for index, item in enumerate(attachments):
        item_result: dict[str, Any] = {"index": index, "status": "invalid"}
        result["attachments"].append(item_result)

        if not isinstance(item, dict):
            item_result["error"] = "Attachment entry must be an object."
            continue

        kind, relative_path = item.get("type"), item.get("path")
        item_result.update({"type": kind, "path": relative_path})

        if kind not in ALLOWED_EXTENSIONS:
            item_result["error"] = f"Unsupported attachment type: {kind!r}."
            continue
        if not isinstance(relative_path, str) or not relative_path.strip():
            item_result["error"] = "Attachment path is missing."
            continue

        resolved = (claim_path.parent / relative_path).resolve()
        if not is_within(resolved, data_root):
            item_result["error"] = "Attachment path escapes the data directory."
            continue
        if resolved.suffix.lower() not in ALLOWED_EXTENSIONS[kind]:
            item_result["error"] = f"File extension is not valid for type {kind!r}."
            continue
        if not resolved.is_file():
            item_result["status"] = "missing"
            item_result["error"] = "Attachment file does not exist."
            continue

        item_result["status"] = "present"
        item_result["resolved_path"] = str(resolved)

    bad_attachments = [
        item for item in result["attachments"] if item["status"] != "present"
    ]
    if bad_attachments and not result["errors"]:
        result["errors"].append("One or more attachments are missing or invalid.")

    if not result["errors"] and not bad_attachments:
        result["status"] = "validated"

    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate a VeriClaim claim JSON and its attachment files."
    )
    parser.add_argument(
        "claim_json",
        type=Path,
        help="Path to claim.json or a claims JSON file containing one claim object.",
    )
    parser.add_argument(
        "--data-root",
        type=Path,
        default=Path(__file__).parent / "data",
        help="Allowed root directory for claim attachments (default: ./data).",
    )
    args = parser.parse_args()

    report = validate_claim(args.claim_json, args.data_root)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "validated" else 2


if __name__ == "__main__":
    sys.exit(main())
