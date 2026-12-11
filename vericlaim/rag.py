from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from .errors import InvalidInputError
from .models import ContractClause, RetrievalResult


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def load_contract(path: str | Path) -> tuple[ContractClause, ...]:
    contract_path = Path(path).resolve()
    if not contract_path.exists():
        raise InvalidInputError(f"contract not found: {contract_path}")
    content = contract_path.read_text(encoding="utf-8")
    matches = list(re.finditer(r"^##\s+Clause\s+(C-\d+)\s+-\s+(.+)$", content, flags=re.MULTILINE))
    if not matches:
        raise InvalidInputError("no clauses found in contract")
    clauses: list[ContractClause] = []
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(content)
        text = content[start:end].strip()
        clauses.append(
            ContractClause(
                clause_id=match.group(1),
                title=match.group(2).strip(),
                text=text,
                source_ref=f"{contract_path.name}#{match.group(1)}",
            )
        )
    return tuple(clauses)


ALIASES = {
    "C-01": {"collision", "choc", "impact", "accident", "dommage", "damage"},
    "C-02": {"mechanical", "mecanique", "engine", "moteur", "panne"},
    "C-03": {"missing", "manquant", "manquante", "preuve", "evidence", "document"},
    "C-04": {"contradiction", "contradictions", "inconsistency", "incoherence", "fraud", "fraude", "date", "amount", "montant"},
    "C-05": {"franchise", "deductible", "eligible", "indemnisation"},
}

NEGATION_TOKENS = {
    "without",
    "sans",
    "not",
    "no",
    "never",
    "aucun",
    "aucune",
    "non",
    "excluding",
    "excluded",
    "uninsured",
}


def _active_query_tokens(query: str) -> set[str]:
    """Remove an alias term when it is explicitly negated nearby."""
    tokens = re.findall(r"[a-z0-9]+", _normalize(query))
    active: set[str] = set()
    for index, token in enumerate(tokens):
        if token in NEGATION_TOKENS:
            continue
        previous_tokens = tokens[max(0, index - 3):index]
        if any(previous in NEGATION_TOKENS for previous in previous_tokens):
            continue
        active.add(token)
    return active


def retrieve_clauses(
    query: str,
    clauses: tuple[ContractClause, ...],
    top_k: int = 3,
) -> RetrievalResult:
    query_tokens = _active_query_tokens(query)
    ranked: list[tuple[int, ContractClause]] = []
    for clause in clauses:
        alias_score = len(query_tokens.intersection(ALIASES.get(clause.clause_id, set())))
        score = alias_score
        if score > 0:
            ranked.append((score, clause))
    ranked.sort(key=lambda item: (-item[0], item[1].clause_id))
    selected = tuple(clause for _, clause in ranked[:top_k])
    return RetrievalResult(
        query=query,
        clauses=selected,
        status="found" if selected else "not_found",
    )
