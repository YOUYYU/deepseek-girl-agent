import re

_SECRET_PATTERNS = (
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{12,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
    re.compile(r"(?i)\b(?:api[_ -]?key|access[_ -]?token|secret)\s*[:=]\s*[^\s,;]{8,}"),
    re.compile(r"(?i)\b(?:password|passwd|pwd)\s*[:=]\s*[^\s,;]{4,}"),
    re.compile(r"(?i)\b(?:cookie|set-cookie)\s*:\s*[^\r\n]{8,}"),
)


def contains_secret(value: str) -> bool:
    return any(pattern.search(value) for pattern in _SECRET_PATTERNS)


def contains_secret_in(values: list[str]) -> bool:
    return any(contains_secret(value) for value in values if value)
