from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path

DEFAULT_EXCLUDED_PARTS = frozenset({"debug", ".git", ".venv", "__pycache__"})


def safe_component(name: str, max_bytes: int = 225) -> str:
    """Return a path component that stays within Archive.org's byte-length limit."""
    encoded = name.encode("utf-8")
    if len(encoded) <= max_bytes:
        return name

    base, suffix = name, ""
    if "." in name:
        stem, ext = name.rsplit(".", 1)
        ext_suffix = f".{ext}"
        # Only preserve the extension when it leaves room for a basename;
        # an extension longer than the limit would otherwise yield an
        # extension-only component that discards the file's identity.
        if len(ext_suffix.encode("utf-8")) < max_bytes:
            base, suffix = stem, ext_suffix

    encoded_base = base.encode("utf-8")
    valid_len = min(max_bytes - len(suffix.encode("utf-8")), len(encoded_base))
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
    # os.walk with followlinks=False (the default) never descends into
    # symlinked directories, on every supported Python version, unlike
    # Path.rglob whose symlink handling varies by release. Symlinked
    # *files* the user placed in the tree are still uploaded.
    for dirpath, dirnames, filenames in os.walk(source_dir):
        dirnames[:] = sorted(d for d in dirnames if d not in excluded)
        for filename in sorted(filenames):
            path = Path(dirpath) / filename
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
