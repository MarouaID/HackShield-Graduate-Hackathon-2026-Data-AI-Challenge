"""Serve the local VeriClaim review dashboard and its synthetic-case API."""

from __future__ import annotations

import argparse
import json
import re
import time
from dataclasses import asdict, is_dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from .person_a.extractors import CLAIMS_PATH, DATA_ROOT
from .person_a.loader import POLICIES_PATH, load_and_extract, read_json


FRONTEND_DIR = Path(__file__).resolve().parent / "frontend"
EXPECTED_PATH = DATA_ROOT / "synthetic-dataset" / "expected-results.json"
CONTRACT_PATH = DATA_ROOT / "synthetic-dataset" / "contracts" / "auto-policy-synthetic.md"


def _json_value(value):
    if is_dataclass(value):
        return asdict(value)
    if isinstance(value, list):
        return [_json_value(item) for item in value]
    if isinstance(value, dict):
        return {key: _json_value(item) for key, item in value.items()}
    return value


def _expected_by_id() -> dict[str, dict]:
    return {item["claim_id"]: item for item in read_json(EXPECTED_PATH)}


def _contract_clause_ids() -> list[str]:
    text = CONTRACT_PATH.read_text(encoding="utf-8")
    return re.findall(r"^## Clause (C-\d{2})", text, flags=re.MULTILINE)


def get_case_payload(claim_id: str) -> dict:
    """Return a case's processed fields, evidence, and clearly labeled test reference."""
    started = time.perf_counter()
    result = load_and_extract(claim_id)
    validation = result["validation"]
    case = validation.get("claim_case", {})
    policy = validation.get("policy") or {}
    evidence_store = result.get("extraction", {})
    expected = _expected_by_id().get(claim_id)
    if expected is None:
        raise KeyError(f"No synthetic reference result found for {claim_id}")

    attachments = []
    for item in validation.get("resolved_attachments", []):
        attachments.append({
            "name": Path(str(item.get("path") or "piece")).name,
            "type": item.get("type"),
            "status": item.get("status"),
            "error": item.get("error"),
        })

    incident = case.get("incident") or {}
    return {
        "claim_id": claim_id,
        "domain": case.get("domain", "auto"),
        "incident": incident,
        "estimated_amount_eur": case.get("estimated_amount_eur"),
        "validation": {
            "status": validation.get("status"),
            "errors": validation.get("errors", []),
            "warnings": validation.get("warnings", []),
        },
        "policy": policy,
        "attachments": attachments,
        "evidence_store": _json_value(evidence_store),
        "evidence_store_status": "partial_person_a",
        "contract_clause_ids": _contract_clause_ids(),
        "image_analysis": _json_value(result.get("image_analysis", {})),
        "extraction_error": result.get("extraction_error"),
        "decision_engine": {
            "status": "not_integrated",
            "message": "Le raisonneur contrat, l'analyse fraude et l'arbitre ne sont pas encore connectes a cette interface.",
        },
        "benchmark_reference": expected,
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
    }


def list_case_summaries() -> list[dict]:
    claims = read_json(CLAIMS_PATH)
    expected = _expected_by_id()
    summaries = []
    for claim in claims:
        claim_id = claim["claim_id"]
        payload = get_case_payload(claim_id)
        incident = payload["incident"]
        summaries.append({
            "claim_id": claim_id,
            "incident_type": incident.get("type", "sinistre auto"),
            "incident_date": incident.get("date"),
            "description": incident.get("description", ""),
            "amount_eur": payload.get("estimated_amount_eur"),
            "validation_status": payload["validation"]["status"],
            "evidence_count": len(payload["evidence_store"].get("evidences", [])),
            "route_reference": expected[claim_id]["route"],
        })
    return summaries


class VeriClaimHandler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict | list) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802 - required by BaseHTTPRequestHandler
        parsed = urlparse(self.path)
        if parsed.path == "/api/cases":
            try:
                self._json(200, {"cases": list_case_summaries()})
            except (OSError, ValueError, KeyError) as exc:
                self._json(500, {"error": str(exc)})
            return

        if parsed.path.startswith("/api/cases/"):
            claim_id = unquote(parsed.path.removeprefix("/api/cases/"))
            try:
                self._json(200, get_case_payload(claim_id))
            except KeyError as exc:
                self._json(404, {"error": str(exc)})
            except (OSError, ValueError) as exc:
                self._json(500, {"error": str(exc)})
            return

        relative = "index.html" if parsed.path in {"", "/"} else parsed.path.lstrip("/")
        target = (FRONTEND_DIR / relative).resolve()
        try:
            target.relative_to(FRONTEND_DIR.resolve())
        except ValueError:
            self._json(403, {"error": "Path not allowed"})
            return
        if not target.is_file():
            self._json(404, {"error": "Page or asset not found"})
            return
        content_types = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8"}
        self._send(200, target.read_bytes(), content_types.get(target.suffix, "application/octet-stream"))

    def log_message(self, _format: str, *_args) -> None:
        return


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the local VeriClaim dashboard.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind locally by default")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), VeriClaimHandler)
    print(f"VeriClaim dashboard: http://{args.host}:{args.port}")
    print("Press Ctrl+C to stop the local server.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDashboard stopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
