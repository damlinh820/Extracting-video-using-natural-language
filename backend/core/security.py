"""Security helpers: path traversal prevention, upload validation, input sanitization."""

from __future__ import annotations

import re
from pathlib import Path

ALLOWED_VIDEO_EXTENSIONS = {".mp4"}
ALLOWED_VIDEO_MIME_PREFIXES = ("video/mp4", "application/octet-stream", "")
_CLASS_NAME_RE = re.compile(r"^[a-zA-Z0-9_\- ]{1,64}$")
_SAFE_FILENAME_CHARS_RE = re.compile(r"[^a-zA-Z0-9._\-]")


class SecurityValidationError(ValueError):
    """Raised when user input violates security or format validation rules."""


def sanitize_original_filename(filename: str | None) -> str:
    """Strip directory components and unsafe characters from an uploaded filename."""
    if not filename:
        return "upload.mp4"
    # Normalize Windows/POSIX separators so basename extraction works cross-platform
    normalized = filename.replace("\\", "/")
    base = Path(normalized).name.strip()
    if not base or base in {".", ".."}:
        return "upload.mp4"
    cleaned = _SAFE_FILENAME_CHARS_RE.sub("_", base)
    return cleaned[:200]


def validate_mp4_upload_meta(filename: str | None, content_type: str | None) -> str:
    """Validate uploaded filename extension and content-type header."""
    cleaned = sanitize_original_filename(filename)
    ext = Path(cleaned).suffix.lower()
    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        raise SecurityValidationError(
            f"Định dạng file không được hỗ trợ ('{ext or 'none'}'). Chỉ chấp nhận .mp4."
        )
    ctype = (content_type or "").split(";")[0].strip().lower()
    if ctype and ctype not in ALLOWED_VIDEO_MIME_PREFIXES:
        raise SecurityValidationError(
            f"Content-Type không hợp lệ ('{ctype}'). Chỉ chấp nhận video/mp4."
        )
    return cleaned


def safe_resolve_under(base_dir: Path, relative_or_child_path: str | Path) -> Path:
    """Resolve a path and guarantee it remains strictly inside base_dir."""
    base_resolved = base_dir.resolve()
    raw = str(relative_or_child_path).replace("\\", "/")
    candidate_input = Path(raw)
    if candidate_input.is_absolute():
        raise SecurityValidationError("Absolute paths are not permitted.")
    resolved = (base_resolved / candidate_input).resolve()
    try:
        resolved.relative_to(base_resolved)
    except ValueError as exc:
        raise SecurityValidationError("Path traversal detected outside allowed directory.") from exc
    if resolved == base_resolved:
        raise SecurityValidationError("Target path cannot be the base directory itself.")
    return resolved


def validate_class_name(class_name: str) -> str:
    """Validate class_name query parameter against strict alphanumeric/space pattern."""
    stripped = class_name.strip()
    if not stripped or not _CLASS_NAME_RE.match(stripped):
        raise SecurityValidationError(
            "Tham số class_name không hợp lệ (chỉ cho phép chữ, số, '_', '-', khoảng trắng)."
        )
    return stripped
