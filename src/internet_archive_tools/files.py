from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

DEFAULT_EXCLUDED_PARTS = frozenset({"debug", ".git", ".venv", "__pycache__"})


def safe_component(name: str, max_bytes: int = 225) -> str:
    """Return a path component that stays within Archive.org's byte-length limit."""
    encoded = name.encode("utf-8")
    if len(encoded) <= max_bytes:
        return name

    if "." in name:
        base, ext = name.rsplit(".", 1)
        suffix = f".{ext}"
        max_base_bytes = max_bytes - len(suffix.encode("utf-8"))
    else:
        base = name
        suffix = ""
        max_base_bytes = max_bytes

    encoded_base = base.encode("utf-8")
    valid_len = max_base_bytes
    while valid_len > 0:
        try:
            truncated = encoded_base[:valid_len].decode("utf-8")
            return f"{truncated}{suffix}"
        except UnicodeDecodeError:
            valid_len -= 1

    return suffix[:max_bytes]


def build_upload_file_map(
    source_dir: Path,
    *,
    excluded_parts: Iterable[str] = DEFAULT_EXCLUDED_PARTS,
) -> dict[str, str]:
    """Build the remote-name to local-path map expected by internetarchive.upload."""
    excluded = set(excluded_parts)
    source_dir = source_dir.expanduser().resolve()
    if not source_dir.is_dir():
        raise FileNotFoundError(f"source directory does not exist: {source_dir}")

    file_map: dict[str, str] = {}
    for path in sorted(source_dir.rglob("*")):
        if not path.is_file():
            continue

        relative_path = path.relative_to(source_dir)
        if excluded.intersection(relative_path.parts):
            continue

        remote_name = "/".join(safe_component(part) for part in relative_path.parts)
        if remote_name in file_map:
            raise ValueError(
                f"remote name collision after truncation: {file_map[remote_name]} and {path}"
                f" both map to {remote_name}"
            )
        file_map[remote_name] = str(path)

    return file_map


def normalize_prefix(prefix: str) -> str:
    """Return ``prefix`` as a remote folder prefix ("a/b/"), or "" for the item root."""
    prefix = prefix.strip().strip("/")
    return f"{prefix}/" if prefix else ""
