"""Runtime validation for the JSON contracts exchanged by VeriClaim."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
CONTRACTS_ROOT = REPOSITORY_ROOT / "contracts"


class ContractValidationError(ValueError):
    """Raised when a payload does not satisfy one of the public contracts."""


@lru_cache(maxsize=None)
def _validator(contract_name: str) -> Draft202012Validator:
    path = CONTRACTS_ROOT / f"{contract_name}.schema.json"
    if not path.is_file():
        raise ContractValidationError(f"contract schema not found: {path}")
    try:
        schema = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ContractValidationError(f"invalid contract schema: {path}") from exc
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.check_schema(schema) or [], key=str)
    if errors:
        raise ContractValidationError(f"invalid contract schema: {path}")
    return validator


def validate_contract(contract_name: str, payload: Any) -> Any:
    """Validate and return a payload using a repository JSON Schema.

    The returned object is the original payload so callers can use this as a
    boundary check without changing their existing dataclass flow.
    """
    validator = _validator(contract_name)
    errors = sorted(validator.iter_errors(payload), key=lambda error: list(error.path))
    if errors:
        details: list[str] = []
        for error in errors[:5]:
            location = ".".join(str(part) for part in error.path) or "$"
            details.append(f"{location}: {error.message}")
        suffix = "" if len(errors) <= 5 else f" (+{len(errors) - 5} more)"
        raise ContractValidationError(
            f"{contract_name} contract validation failed: {'; '.join(details)}{suffix}"
        )
    return payload
