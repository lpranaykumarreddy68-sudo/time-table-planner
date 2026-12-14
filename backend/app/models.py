"""MongoDB collection names and normalization helpers."""

from datetime import datetime, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def norm_text(value: str | None) -> str:
    """Normalize text for case-insensitive, whitespace-trimmed deduplication."""
    if not value:
        return ""
    return " ".join(value.strip().split()).lower()


def norm_code(value: str | None) -> str:
    """Normalize academic/employee codes (trimmed uppercase)."""
    if not value:
        return ""
    return " ".join(value.strip().split()).upper()


def clean_doc(doc: dict | None) -> dict | None:
    """Strip internal MongoDB `_id` and normalized keys before returning via API."""
    if not doc:
        return None
    return {
        k: v
        for k, v in doc.items()
        if k != "_id" and not k.endswith("_norm")
    }
