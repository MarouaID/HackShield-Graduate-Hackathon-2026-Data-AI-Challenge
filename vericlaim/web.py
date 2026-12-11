"""Serve the local VeriClaim review dashboard and its synthetic-case API."""

from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
import os
import re
import secrets
import smtplib
import ssl
import threading
import time
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
from email.message import EmailMessage
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

from .person_a.extractors import (
    CLAIMS_PATH,
    DATA_ROOT,
    extract_estimate_evidence,
    extract_form_evidence,
)
from .person_a.loader import (
    POLICIES_PATH,
    load_and_extract,
    read_json,
    validate_bundle,
)
from .pipeline import run_claim


FRONTEND_DIR = Path(__file__).resolve().parent / "frontend"
EXPECTED_PATH = DATA_ROOT / "synthetic-dataset" / "expected-results.json"
CONTRACT_PATH = DATA_ROOT / "synthetic-dataset" / "contracts" / "auto-policy-synthetic.md"
LOCAL_STATE_DIR = Path(__file__).resolve().parents[1] / ".local-demo"
UPLOADS_DIR = DATA_ROOT / "local-demo"
SUBMISSIONS_PATH = LOCAL_STATE_DIR / "submissions.json"
COMPLAINTS_PATH = LOCAL_STATE_DIR / "complaints.json"


def _load_local_env() -> None:
    """Load simple KEY=VALUE settings from the repo's ignored .env file.

    Environment variables already set by the operating system take precedence.
    This keeps secrets out of source code and works without an extra dependency.
    """
    env_path = Path(__file__).resolve().parents[1] / ".env"
    try:
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


_load_local_env()

SMTP_HOST = os.environ.get("VERICLAIM_SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("VERICLAIM_SMTP_PORT", "587"))
SMTP_USERNAME = os.environ.get("VERICLAIM_SMTP_USERNAME", "")
SMTP_PASSWORD = os.environ.get("VERICLAIM_SMTP_PASSWORD", "")
SMTP_FROM = os.environ.get("VERICLAIM_SMTP_FROM", "")
ADMIN_NOTIFICATION_EMAIL = os.environ.get("VERICLAIM_ADMIN_NOTIFICATION_EMAIL", "")
SUPPORT_PHONE = os.environ.get("VERICLAIM_SUPPORT_PHONE", "à configurer par l’équipe")
REVIEW_TIME_ESTIMATE = os.environ.get(
    "VERICLAIM_REVIEW_TIME_ESTIMATE", "1–3 jours ouvrés (estimation de démonstration)"
)
MAX_REQUEST_BYTES = 18 * 1024 * 1024
MAX_FILE_BYTES = 4 * 1024 * 1024
MAX_FILES = 8
SESSION_SECONDS = 4 * 60 * 60
SESSION_LOCK = threading.RLock()
SESSIONS: dict[str, dict] = {}
SUBMISSIONS_LOCK = threading.RLock()
DEMO_USERS = {
    os.environ.get("VERICLAIM_CLIENT_EMAIL", "client@neurax.demo").lower(): {
        "role": "client",
        "password": os.environ.get("VERICLAIM_CLIENT_PASSWORD", "client-demo"),
    },
    os.environ.get("VERICLAIM_ADMIN_EMAIL", "admin@neurax.demo").lower(): {
        "role": "admin",
        "password": os.environ.get("VERICLAIM_ADMIN_PASSWORD", "admin-demo"),
    },
}
UPLOAD_TYPES = {
    ".pdf": "pdf",
}


def _password_digest(password: str) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), b"vericlaim-local-demo", 160_000)


def _load_submissions() -> list[dict]:
    with SUBMISSIONS_LOCK:
        if not SUBMISSIONS_PATH.exists():
            return []
        try:
            rows = json.loads(SUBMISSIONS_PATH.read_text(encoding="utf-8"))
            return rows if isinstance(rows, list) else []
        except (OSError, json.JSONDecodeError):
            return []


def _save_submissions(rows: list[dict]) -> None:
    LOCAL_STATE_DIR.mkdir(parents=True, exist_ok=True)
    temporary = SUBMISSIONS_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(SUBMISSIONS_PATH)


def _load_complaints() -> list[dict]:
    with SUBMISSIONS_LOCK:
        if not COMPLAINTS_PATH.exists():
            return []
        try:
            rows = json.loads(COMPLAINTS_PATH.read_text(encoding="utf-8"))
            return rows if isinstance(rows, list) else []
        except (OSError, json.JSONDecodeError):
            return []


def _save_complaints(rows: list[dict]) -> None:
    LOCAL_STATE_DIR.mkdir(parents=True, exist_ok=True)
    temporary = COMPLAINTS_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(COMPLAINTS_PATH)


def _send_email(recipient: str, subject: str, body: str) -> str:
    """Send a short notification only when SMTP is configured; never block the workflow."""
    if not recipient or not SMTP_HOST or not SMTP_FROM:
        return "not_configured"
    message = EmailMessage()
    message["From"] = SMTP_FROM
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    try:
        context = ssl.create_default_context()
        if SMTP_PORT == 465:
            with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=context, timeout=10) as server:
                if SMTP_USERNAME:
                    server.login(SMTP_USERNAME, SMTP_PASSWORD)
                server.send_message(message)
        else:
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as server:
                server.starttls(context=context)
                if SMTP_USERNAME:
                    server.login(SMTP_USERNAME, SMTP_PASSWORD)
                server.send_message(message)
        return "sent"
    except (OSError, smtplib.SMTPException) as exc:
        return f"failed: {type(exc).__name__}"


def _session_payload(session: dict | None) -> dict:
    if not session:
        return {"authenticated": False}
    return {
        "authenticated": True,
        "role": session["role"],
        "email": session["email"],
        "csrf_token": session["csrf_token"],
    }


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
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict | list) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length < 1 or length > MAX_REQUEST_BYTES:
            raise ValueError("Request body is empty or exceeds the 18 MB demo limit.")
        try:
            value = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ValueError("Request body must be valid JSON.") from exc
        if not isinstance(value, dict):
            raise ValueError("Request body must be a JSON object.")
        return value

    def _session(self) -> dict | None:
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except Exception:
            return None
        morsel = cookie.get("vericlaim_session")
        if not morsel:
            return None
        token = morsel.value
        with SESSION_LOCK:
            session = SESSIONS.get(token)
            if session and session["expires_at"] > time.time():
                return session
            SESSIONS.pop(token, None)
        return None

    def _require_role(self, role: str | None = None) -> dict | None:
        session = self._session()
        if session and (role is None or session["role"] == role):
            return session
        self._json(401 if not session else 403, {"error": "Authentication or role access required."})
        return None

    def _same_origin(self) -> bool:
        origin = self.headers.get("Origin")
        return not origin or origin == f"http://{self.headers.get('Host', '')}"

    def _require_csrf(self, session: dict) -> bool:
        if not self._same_origin() or not secrets.compare_digest(
            self.headers.get("X-CSRF-Token", ""), session["csrf_token"]
        ):
            self._json(403, {"error": "Request origin or CSRF token is invalid."})
            return False
        return True

    def _set_session_cookie(self, token: str, max_age: int) -> None:
        self.send_header(
            "Set-Cookie",
            f"vericlaim_session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={max_age}",
        )

    def _public_submission(self, item: dict, client_view: bool) -> dict:
        result = {
            "claim_id": item["claim_id"],
            "policy_id": item.get("policy_id"),
            "incident_date": item["incident_date"],
            "incident_type": item["incident_type"],
            "description": item["description"],
            "estimated_amount_eur": item["estimated_amount_eur"],
            "status": item["status"],
            "status_message": item.get("status_message", ""),
            "created_at": item["created_at"],
            "attachments": [
                {"filename": file["filename"], "type": file["type"], "size_bytes": file["size_bytes"]}
                for file in item["attachments"]
            ],
        }
        if not client_view:
            result.update({
                "owner_email": item["owner_email"],
                "validation": item["validation"],
                "evidence_store": item["evidence_store"],
                "rag_analysis": item.get("rag_analysis"),
                "pipeline_trace": item.get("pipeline_trace"),
                "human_review_reasons": item["human_review_reasons"],
                "decision_status": "integrated",
                "decision": item.get("decision"),
                "retrieval": item.get("retrieval"),
                "human_review_case": item.get("human_review_case"),
                "final_decision": item.get("final_decision"),
                "client_confirmation_email_status": item.get("client_confirmation_email_status", "not_configured"),
                "admin_notification_email_status": item.get("admin_notification_email_status", "not_configured"),
                "review_required": True,
            })
        elif item.get("status") == "decision_sent" and item.get("final_decision"):
            result["final_decision"] = item["final_decision"]
        return result

    def _handle_login(self) -> None:
        if not self._same_origin():
            self._json(403, {"error": "Cross-origin login is not allowed."})
            return
        try:
            payload = self._read_json()
        except ValueError as exc:
            self._json(400, {"error": str(exc)})
            return
        email = str(payload.get("email", "")).strip().lower()
        password = str(payload.get("password", ""))
        account = DEMO_USERS.get(email)
        supplied = _password_digest(password)
        expected = _password_digest(account["password"] if account else secrets.token_urlsafe(24))
        if not account or not secrets.compare_digest(supplied, expected):
            self._json(401, {"error": "Adresse e-mail ou mot de passe incorrect."})
            return
        token = secrets.token_urlsafe(32)
        session = {
            "email": email,
            "role": account["role"],
            "csrf_token": secrets.token_urlsafe(24),
            "expires_at": time.time() + SESSION_SECONDS,
        }
        with SESSION_LOCK:
            SESSIONS[token] = session
        body = json.dumps(_session_payload(session), ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self._set_session_cookie(token, SESSION_SECONDS)
        self.end_headers()
        self.wfile.write(body)

    def _create_submission(self, session: dict) -> None:
        try:
            payload = self._read_json()
        except ValueError as exc:
            self._json(400, {"error": str(exc)})
            return
        files = payload.get("files", [])
        if not isinstance(files, list) or len(files) > MAX_FILES:
            self._json(400, {"error": f"Provide at most {MAX_FILES} files."})
            return
        if not files:
            self._json(400, {"error": "Provide one PDF repair estimate."})
            return
        claim_id = "CLM-NX-" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S") + "-" + secrets.token_hex(2).upper()
        claim_dir = UPLOADS_DIR / claim_id
        claim_dir.mkdir(parents=True, exist_ok=False)
        attachments: list[dict] = []
        total_size = 0
        try:
            for index, item in enumerate(files, start=1):
                if not isinstance(item, dict):
                    raise ValueError("Each upload must contain a filename and base64 data.")
                original_name = Path(str(item.get("filename", ""))).name
                suffix = Path(original_name).suffix.lower()
                if not original_name or suffix not in UPLOAD_TYPES:
                    raise ValueError(f"Unsupported file type: {original_name or 'unnamed'}")
                encoded = str(item.get("content_base64", ""))
                if "," in encoded and encoded.startswith("data:"):
                    encoded = encoded.split(",", 1)[1]
                try:
                    content = base64.b64decode(encoded, validate=True)
                except (binascii.Error, ValueError) as exc:
                    raise ValueError(f"Invalid upload encoding for {original_name}.") from exc
                if not content or len(content) > MAX_FILE_BYTES:
                    raise ValueError(f"{original_name} is empty or exceeds 4 MB.")
                total_size += len(content)
                if total_size > 12 * 1024 * 1024:
                    raise ValueError("Combined uploads exceed the 12 MB demo limit.")
                stored_name = f"piece-{index:02d}{suffix}"
                (claim_dir / stored_name).write_bytes(content)
                attachments.append({
                    "type": UPLOAD_TYPES[suffix],
                    "path": stored_name,
                    "filename": original_name,
                    "size_bytes": len(content),
                })

            incident_date = str(payload.get("incident_date", ""))
            incident_type = str(payload.get("incident_type", ""))
            description = str(payload.get("description", "")).strip()
            amount = float(payload.get("estimated_amount_eur", 0))
            policy_id = str(payload.get("policy_id", ""))
            claim = {
                "claim_id": claim_id,
                "_source_ref": "claim.json",
                "policy_id": policy_id,
                "incident": {"date": incident_date, "type": incident_type, "description": description},
                "estimated_amount_eur": amount,
                "attachments": [{"type": row["type"], "path": row["path"]} for row in attachments],
            }
            claim_json_path = claim_dir / "claim.json"
            claim_json_path.write_text(json.dumps(claim, ensure_ascii=False, indent=2), encoding="utf-8")
            policies = read_json(POLICIES_PATH)
            policy = next((row for row in policies if row.get("policy_id") == policy_id), None)
            validation = validate_bundle(claim, policy, claim_json_path)

            evidence = extract_form_evidence(claim)
            extraction_errors: list[str] = []
            try:
                evidence.extend(extract_estimate_evidence(claim, claim_json_path))
            except (OSError, RuntimeError, ValueError) as exc:
                extraction_errors.append(str(exc))

            estimate_present = any(
                item.attributes.get("amount_eur") is not None
                for item in evidence
                if item.source_type == "pdf"
            )
            has_document = any(row["type"] == "pdf" for row in attachments)
            estimate_marked_missing = any(
                item.attributes.get("repair_estimate_attached") is False
                for item in evidence
            )
            if estimate_marked_missing:
                extraction_errors.append("Repair estimate is missing; human review is required.")
            if has_document and not estimate_present:
                extraction_errors.append("No repair-estimate fields could be extracted from the attached document.")

            reasons = list(validation["errors"])
            reasons.extend(validation["warnings"])
            reasons.extend(extraction_errors)
            analysis: dict | None = None
            if not validation["errors"]:
                try:
                    analysis = run_claim(
                        claim_json_path,
                        POLICIES_PATH,
                        CONTRACT_PATH,
                        claim_id=claim_id,
                    )
                except (OSError, RuntimeError, ValueError, KeyError) as exc:
                    extraction_errors.append(f"Complete analysis failed: {exc}")
                    reasons.append(f"Complete analysis failed: {exc}")

            if analysis:
                decision = analysis["decision"]
                if reasons:
                    status = "needs_human_review"
                    decision_for_users = decision
                elif decision["route"] == "fraud_review":
                    status = "fraud_review"
                    decision_for_users = decision
                elif decision["route"] == "human_review":
                    status = "needs_human_review"
                    decision_for_users = decision
                else:
                    status = "awaiting_human_approval"
                    decision_for_users = decision
                evidence_store = analysis["evidence_store"]
                reasons.extend(analysis.get("extraction_errors", []))
                human_review_case = analysis.get("human_review_case")
                if status == "awaiting_human_approval":
                    human_review_case = {
                        "claim_id": claim_id,
                        "reason": "mandatory_human_approval",
                        "route": "human_review",
                        "priority": "low",
                        "status": "open",
                        "requested_actions": ["approve_or_adjust_recommendation"],
                    }
                retrieval = analysis["retrieval"]
            else:
                # Keep a schema-valid, inspectable intake state even when later analysis fails.
                from .models import ConsistencyReport, EvidenceStore, FraudAssessment

                fallback_issues = reasons or ["Complete decision pipeline could not run."]
                fallback_store = EvidenceStore(
                    claim_id=claim_id,
                    domain="auto",
                    evidences=tuple(evidence),
                    fraud=FraudAssessment(score=0.0, signals=()),
                    consistency=ConsistencyReport(status="ambiguous", issues=tuple(fallback_issues)),
                )
                evidence_store = fallback_store.to_dict()
                decision_for_users = None
                human_review_case = None
                retrieval = {"clauses": []}
                rag_analysis = {"status": "not_run", "error": "Complete analysis could not run."}
                pipeline_trace = {
                    "input_validation": "failed" if validation["errors"] else "ok",
                    "pdf_extraction": {"status": "unknown", "documents": [], "error_count": len(fallback_issues)},
                    "retrieval": {"status": "not_run", "clauses": []},
                    "ollama": {"status": "not_run", "model": None, "latency_ms": None, "citations_valid": False, "error": fallback_issues[0]},
                    "decision_engine": "not_run",
                    "decision_citations_valid": False,
                }
                status = "needs_human_review"
            status_message = {
                "awaiting_human_approval": "Analyse terminée. La recommandation et ses preuves attendent l’approbation d’un gestionnaire.",
                "fraud_review": "Des signaux ou contradictions nécessitent une revue spécialisée.",
                "needs_human_review": "Le dossier nécessite une vérification humaine avant la suite.",
            }[status]
            record = {
                "claim_id": claim_id,
                "owner_email": session["email"],
                "policy_id": policy_id,
                "incident_date": incident_date,
                "incident_type": incident_type,
                "description": description,
                "estimated_amount_eur": amount,
                "status": status,
                "status_message": status_message,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "attachments": attachments,
                "validation": {"status": validation["status"], "errors": validation["errors"], "warnings": validation["warnings"]},
                "evidence_store": evidence_store,
                "decision": decision_for_users,
                "final_decision": None,
                "retrieval": retrieval,
                "rag_analysis": _json_value(analysis.get("rag_analysis")) if analysis else rag_analysis,
                "pipeline_trace": _json_value(analysis.get("pipeline_trace")) if analysis else pipeline_trace,
                "human_review_case": human_review_case,
                "human_review_reasons": reasons + (analysis.get("evidence_store", {}).get("consistency", {}).get("issues", []) if analysis and status != "decision_ready" else []),
                "claim_directory": str(claim_dir.resolve()),
            }
            rows = _load_submissions()
            rows.insert(0, record)
            _save_submissions(rows)
            record["client_confirmation_email_status"] = _send_email(
                session["email"],
                f"VeriClaim — confirmation du dossier {claim_id}",
                f"Votre dossier {claim_id} a bien été reçu. Son statut actuel est : {status}. Un gestionnaire doit vérifier les preuves et approuver tout résultat avant sa communication.",
            )
            record["admin_notification_email_status"] = _send_email(
                ADMIN_NOTIFICATION_EMAIL,
                f"VeriClaim — nouveau dossier {claim_id}",
                f"Un nouveau dossier {claim_id} a été ajouté à la file de traitement. Statut : {status}.",
            )
            _save_submissions(rows)
            self._json(201, self._public_submission(record, client_view=True))
        except (ValueError, OSError, StopIteration) as exc:
            import shutil
            shutil.rmtree(claim_dir, ignore_errors=True)
            self._json(400, {"error": str(exc)})

    def do_GET(self) -> None:  # noqa: N802 - required by BaseHTTPRequestHandler
        parsed = urlparse(self.path)
        if parsed.path == "/api/session":
            self._json(200, _session_payload(self._session()))
            return
        if parsed.path == "/api/config":
            self._json(200, {
                "support_phone": SUPPORT_PHONE,
                "review_time_estimate": REVIEW_TIME_ESTIMATE,
                "notice": "Démonstration hackathon ; coordonnées et délais non officiels AXA.",
            })
            return
        if parsed.path == "/api/client/claims":
            session = self._require_role("client")
            if session:
                rows = [row for row in _load_submissions() if row["owner_email"] == session["email"]]
                self._json(200, {"claims": [self._public_submission(row, client_view=True) for row in rows]})
            return
        if parsed.path == "/api/client/complaints":
            session = self._require_role("client")
            if session:
                rows = [row for row in _load_complaints() if row["owner_email"] == session["email"]]
                self._json(200, {"complaints": rows})
            return
        if parsed.path == "/api/admin/claims":
            if self._require_role("admin"):
                self._json(200, {"claims": [self._public_submission(row, client_view=False) for row in _load_submissions()]})
            return
        if parsed.path == "/api/admin/complaints":
            if self._require_role("admin"):
                self._json(200, {"complaints": _load_complaints()})
            return
        if parsed.path == "/api/cases":
            if not self._require_role("admin"):
                return
            try:
                self._json(200, {"cases": list_case_summaries()})
            except (OSError, ValueError, KeyError) as exc:
                self._json(500, {"error": str(exc)})
            return

        if parsed.path.startswith("/api/cases/"):
            if not self._require_role("admin"):
                return
            claim_id = unquote(parsed.path.removeprefix("/api/cases/"))
            try:
                self._json(200, get_case_payload(claim_id))
            except KeyError as exc:
                self._json(404, {"error": str(exc)})
            except (OSError, ValueError) as exc:
                self._json(500, {"error": str(exc)})
            return

        file_match = re.fullmatch(r"/api/admin/claims/([^/]+)/files/(\d+)", parsed.path)
        if file_match:
            session = self._require_role()
            if not session:
                return
            claim_id, index_text = file_match.groups()
            item = next((row for row in _load_submissions() if row["claim_id"] == claim_id), None)
            if not item or (session["role"] != "admin" and item["owner_email"] != session["email"]):
                self._json(404, {"error": "File not found."})
                return
            index = int(index_text)
            if index >= len(item["attachments"]):
                self._json(404, {"error": "File not found."})
                return
            file_info = item["attachments"][index]
            path = (Path(item["claim_directory"]) / f"piece-{index + 1:02d}{Path(file_info['filename']).suffix.lower()}").resolve()
            try:
                path.relative_to(UPLOADS_DIR.resolve())
            except ValueError:
                self._json(403, {"error": "File path is invalid."})
                return
            if not path.is_file():
                self._json(404, {"error": "File not found."})
                return
            content_type = "application/pdf" if path.suffix.lower() == ".pdf" else "application/octet-stream"
            body = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(file_info['filename'])}")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)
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

    def do_POST(self) -> None:  # noqa: N802 - required by BaseHTTPRequestHandler
        parsed = urlparse(self.path)
        if parsed.path == "/api/login":
            self._handle_login()
            return
        if parsed.path == "/api/logout":
            session = self._session()
            if session and not self._require_csrf(session):
                return
            cookie = SimpleCookie()
            try:
                cookie.load(self.headers.get("Cookie", ""))
            except Exception:
                pass
            token = cookie.get("vericlaim_session")
            if token:
                with SESSION_LOCK:
                    SESSIONS.pop(token.value, None)
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Set-Cookie", "vericlaim_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0")
            self.send_header("Content-Length", "2")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b"{}")
            return
        if parsed.path == "/api/client/claims":
            session = self._require_role("client")
            if session and self._require_csrf(session):
                self._create_submission(session)
            return
        if parsed.path == "/api/client/complaints":
            session = self._require_role("client")
            if not session or not self._require_csrf(session):
                return
            try:
                payload = self._read_json()
            except ValueError as exc:
                self._json(400, {"error": str(exc)})
                return
            subject = str(payload.get("subject", "")).strip()[:120]
            message = str(payload.get("message", "")).strip()[:3000]
            claim_id = str(payload.get("claim_id", "")).strip()
            if len(subject) < 4 or len(message) < 10:
                self._json(400, {"error": "Indique un sujet et un message suffisamment détaillé."})
                return
            if claim_id and not any(
                row["claim_id"] == claim_id and row["owner_email"] == session["email"]
                for row in _load_submissions()
            ):
                self._json(404, {"error": "Le dossier associé est introuvable."})
                return
            complaint = {
                "complaint_id": "REC-NX-" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S") + "-" + secrets.token_hex(2).upper(),
                "owner_email": session["email"],
                "claim_id": claim_id or None,
                "subject": subject,
                "message": message,
                "status": "received",
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            complaints = _load_complaints()
            complaints.insert(0, complaint)
            complaint["client_confirmation_email_status"] = _send_email(
                session["email"],
                f"VeriClaim — réclamation {complaint['complaint_id']} reçue",
                f"Votre réclamation {complaint['complaint_id']} a bien été enregistrée. Un gestionnaire doit la consulter.",
            )
            complaint["admin_notification_email_status"] = _send_email(
                ADMIN_NOTIFICATION_EMAIL,
                f"VeriClaim — nouvelle réclamation {complaint['complaint_id']}",
                f"Une réclamation de {session['email']} a été enregistrée. Référence : {complaint['complaint_id']}.",
            )
            _save_complaints(complaints)
            self._json(201, {"complaint": complaint, "support_phone": SUPPORT_PHONE})
            return
        review_match = re.fullmatch(r"/api/admin/claims/([^/]+)/review", parsed.path)
        if review_match:
            session = self._require_role("admin")
            if not session or not self._require_csrf(session):
                return
            try:
                payload = self._read_json()
            except ValueError as exc:
                self._json(400, {"error": str(exc)})
                return
            action = payload.get("action", "approve")
            rows = _load_submissions()
            item = next((row for row in rows if row["claim_id"] == review_match.group(1)), None)
            if not item:
                self._json(404, {"error": "Claim not found."})
                return
            if action == "complete_call":
                final = item.get("final_decision") or {}
                if final.get("delivery_channel") != "call" or item.get("status") != "decision_call_pending":
                    self._json(400, {"error": "Aucune communication téléphonique n’attend d’être confirmée."})
                    return
                final["notification_status"] = "call_recorded_by_human_agent"
                final["communicated_at"] = datetime.now(timezone.utc).isoformat()
                item["status"] = "decision_sent"
                item["status_message"] = "Un gestionnaire a enregistré la communication du résultat par téléphone."
            elif action == "retry_email":
                final = item.get("final_decision") or {}
                if final.get("delivery_channel") != "email" or item.get("status") != "decision_email_pending":
                    self._json(400, {"error": "Aucun email de résultat n’attend une nouvelle tentative."})
                    return
                mail_status = _send_email(
                    item["owner_email"],
                    f"VeriClaim — résultat du dossier {item['claim_id']}",
                    f"Un gestionnaire a validé le résultat de votre dossier {item['claim_id']} : {final['decision']}. Cette application est une démonstration du hackathon, pas un service AXA réel.",
                )
                final["notification_status"] = mail_status
                if mail_status == "sent":
                    final["communicated_at"] = datetime.now(timezone.utc).isoformat()
                    item["status"] = "decision_sent"
                    item["status_message"] = "Le résultat a été envoyé par email après validation humaine."
                else:
                    item["status_message"] = "Nouvelle tentative impossible ; l’email reste en attente."
            elif action == "approve":
                outcome = payload.get("outcome")
                channel = payload.get("delivery_channel")
                if outcome not in {"covered", "not_covered", "undetermined"}:
                    self._json(400, {"error": "Choisissez une issue valide pour la décision humaine."})
                    return
                if channel not in {"email", "call"}:
                    self._json(400, {"error": "Choisissez une communication par email ou par appel."})
                    return
                final = {
                    "decision": outcome,
                    "approved_by": session["email"],
                    "approved_at": datetime.now(timezone.utc).isoformat(),
                    "delivery_channel": channel,
                }
                if channel == "email":
                    mail_status = _send_email(
                        item["owner_email"],
                        f"VeriClaim — résultat du dossier {item['claim_id']}",
                        f"Un gestionnaire a validé le résultat de votre dossier {item['claim_id']} : {outcome}. Cette application est une démonstration du hackathon, pas un service AXA réel.",
                    )
                    final["notification_status"] = mail_status
                    if mail_status == "sent":
                        item["status"] = "decision_sent"
                        item["status_message"] = "Le résultat a été approuvé par un gestionnaire et envoyé par email."
                    else:
                        item["status"] = "decision_email_pending"
                        item["status_message"] = "Le gestionnaire a approuvé le résultat, mais l’email reste à envoyer."
                else:
                    final["notification_status"] = "call_pending"
                    item["status"] = "decision_call_pending"
                    item["status_message"] = "Le résultat est approuvé et attend une communication téléphonique par le gestionnaire."
                item["final_decision"] = final
            else:
                self._json(400, {"error": "Unsupported review action."})
                return
            _save_submissions(rows)
            self._json(200, self._public_submission(item, client_view=False))
            return
        complaint_status_match = re.fullmatch(r"/api/admin/complaints/([^/]+)/status", parsed.path)
        if complaint_status_match:
            session = self._require_role("admin")
            if not session or not self._require_csrf(session):
                return
            try:
                payload = self._read_json()
            except ValueError as exc:
                self._json(400, {"error": str(exc)})
                return
            new_status = payload.get("status")
            if new_status not in {"in_review", "resolved"}:
                self._json(400, {"error": "Unsupported complaint status."})
                return
            complaints = _load_complaints()
            item = next((row for row in complaints if row["complaint_id"] == complaint_status_match.group(1)), None)
            if not item:
                self._json(404, {"error": "Complaint not found."})
                return
            item["status"] = new_status
            item["updated_at"] = datetime.now(timezone.utc).isoformat()
            _save_complaints(complaints)
            self._json(200, {"complaint": item})
            return
        status_match = re.fullmatch(r"/api/admin/claims/([^/]+)/status", parsed.path)
        if status_match:
            session = self._require_role("admin")
            if not session or not self._require_csrf(session):
                return
            try:
                payload = self._read_json()
            except ValueError as exc:
                self._json(400, {"error": str(exc)})
                return
            new_status = payload.get("status")
            allowed = {"in_review", "needs_human_review", "awaiting_client_documents"}
            if new_status not in allowed:
                self._json(400, {"error": "Unsupported administrative status."})
                return
            rows = _load_submissions()
            item = next((row for row in rows if row["claim_id"] == status_match.group(1)), None)
            if not item:
                self._json(404, {"error": "Claim not found."})
                return
            item["status"] = new_status
            item["status_message"] = str(payload.get("message", "Mise à jour par le gestionnaire."))[:300]
            _save_submissions(rows)
            self._json(200, self._public_submission(item, client_view=False))
            return
        self._json(404, {"error": "Endpoint not found."})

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
