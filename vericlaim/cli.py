from __future__ import annotations

import argparse
import json
from pathlib import Path

from .pipeline import run_claim


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the VeriClaim MVP pipeline")
    parser.add_argument("--claim", required=True, help="claim.json or claims.json")
    parser.add_argument("--policies", required=False, help="policies.json")
    parser.add_argument("--contract", required=True, help="synthetic policy markdown")
    parser.add_argument("--claim-id", help="required when --claim contains several claims")
    parser.add_argument("--output", help="optional JSON output path")
    args = parser.parse_args()
    result = run_claim(
        claim_path=args.claim,
        policies_path=args.policies,
        contract_path=args.contract,
        claim_id=args.claim_id,
    )
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)


if __name__ == "__main__":
    main()
