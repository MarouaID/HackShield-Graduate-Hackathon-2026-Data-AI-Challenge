from __future__ import annotations

import argparse
from dataclasses import asdict, is_dataclass
import json
from pathlib import Path

from .pipeline import run_claim


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CLAIMS = REPOSITORY_ROOT / "data" / "synthetic-dataset" / "claims.json"
DEFAULT_POLICIES = REPOSITORY_ROOT / "data" / "synthetic-dataset" / "policies.json"
DEFAULT_CONTRACT = (
    REPOSITORY_ROOT
    / "data"
    / "synthetic-dataset"
    / "contracts"
    / "auto-policy-synthetic.md"
)


def _json_default(value):
    if is_dataclass(value):
        return asdict(value)
    raise TypeError(f"Object is not JSON serializable: {type(value).__name__}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the VeriClaim MVP pipeline")
    parser.add_argument("claim_id", nargs="?", help="synthetic claim ID, for example CLM-SYN-001")
    parser.add_argument("--claim", help="claim.json or claims.json; defaults to the synthetic dataset")
    parser.add_argument("--policies", help="policies.json; defaults to the synthetic dataset")
    parser.add_argument("--contract", help="synthetic policy markdown; defaults to the repository contract")
    parser.add_argument("--claim-id", dest="claim_id_option", help="alternative to the positional claim ID")
    parser.add_argument("--output", help="optional JSON output path")
    parser.add_argument(
        "--intake-only",
        action="store_true",
        help="run Person A validation/extraction without the arbitration pipeline",
    )
    parser.add_argument(
        "--image-model",
        type=Path,
        help="optional local vision checkpoint; only used with --intake-only",
    )
    args = parser.parse_args()
    claim_id = args.claim_id or args.claim_id_option
    if args.claim_id and args.claim_id_option and args.claim_id != args.claim_id_option:
        parser.error("positional claim_id and --claim-id must be identical")
    if not claim_id:
        parser.error("a claim ID is required")

    claim_path = Path(args.claim) if args.claim else DEFAULT_CLAIMS
    policies_path = Path(args.policies) if args.policies else DEFAULT_POLICIES
    contract_path = Path(args.contract) if args.contract else DEFAULT_CONTRACT

    if args.intake_only:
        if args.image_model and not args.image_model.is_file():
            parser.error(f"image model does not exist: {args.image_model}")
        from .person_a.loader import load_and_extract

        result = load_and_extract(claim_id, claim_path, policies_path, args.image_model)
    else:
        if args.image_model:
            parser.error("--image-model requires --intake-only")
        result = run_claim(
            claim_path=claim_path,
            policies_path=policies_path,
            contract_path=contract_path,
            claim_id=claim_id,
        )

    rendered = json.dumps(result, ensure_ascii=False, indent=2, default=_json_default)
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)


if __name__ == "__main__":
    main()
