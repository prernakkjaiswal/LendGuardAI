"""Pre-inference Indian PII scrubber (Aadhaar, PAN, phone, bank, name, address)."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class RedactionResult:
    redacted_text: str
    redaction_count: int
    categories_found: list[str]


_PII_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "PAN",
        re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"),
        "[REDACTED_PAN]",
    ),
    (
        "AADHAAR",
        re.compile(r"\b[2-9][0-9]{3}[\s\-]?[0-9]{4}[\s\-]?[0-9]{4}\b"),
        "[REDACTED_AADHAAR]",
    ),
    (
        "IFSC",
        re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b"),
        "[REDACTED_IFSC]",
    ),
    (
        "EMAIL",
        re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    (
        "PHONE",
        re.compile(r"(?<!\d)(?:\+91[\-\s]?|0)?[6-9][0-9]{9}(?!\d)"),
        "[REDACTED_PHONE]",
    ),
    (
        "BANK_ACCOUNT",
        re.compile(
            r"(?i)((?:account|acct|a/c|bank\s*ac)\s*(?:no\.?|number|#|:)?\s*[:\-]?\s*)([0-9]{9,18})\b"
        ),
        r"\1[REDACTED_ACCOUNT]",
    ),
    (
        "NAME_FIELD",
        re.compile(
            r"(?i)((?:borrower\s*name|applicant\s*name|customer\s*name|pledger\s*name|name\s*of\s*borrower)\s*[:\-]\s*)([^\n,;]+)"
        ),
        r"\1[REDACTED_NAME]",
    ),
    (
        "ADDRESS_FIELD",
        re.compile(
            r"(?i)((?:residential\s*address|permanent\s*address|address)\s*[:\-]\s*)([^\n]+)"
        ),
        r"\1[REDACTED_ADDRESS]",
    ),
]


def scrub_pii(text: str) -> RedactionResult:
    """Mask Indian personal identifiers before any LLM call, RAG query, or persistence."""
    if not text:
        return RedactionResult(redacted_text="", redaction_count=0, categories_found=[])

    redacted = text
    total_count = 0
    found: list[str] = []

    for category, pattern, replacement in _PII_PATTERNS:
        redacted, count = pattern.subn(replacement, redacted)
        if count > 0:
            total_count += count
            found.append(category)

    return RedactionResult(
        redacted_text=redacted,
        redaction_count=total_count,
        categories_found=found,
    )
