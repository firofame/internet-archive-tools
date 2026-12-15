from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

Metadata = dict[str, Any]


def load_metadata(path: Path | None) -> Metadata:
    if path is None:
        return {}

    config_path = path.expanduser()
    with config_path.open("rb") as file:
        config = tomllib.load(file)

    metadata = config.get("metadata")
    if not isinstance(metadata, dict):
        raise ValueError(f"{config_path} must contain a [metadata] table")

    return dict(metadata)


def merge_metadata(base: Metadata, overrides: Metadata) -> Metadata:
    merged = dict(base)
    for key, value in overrides.items():
        if value is None:
            continue
        if key == "subject":
            # Subjects accumulate and are never wiped: an unset/empty
            # override (e.g. no --subject flag) keeps the base subjects.
            if not value:
                continue
            existing = merged.get("subject") or []
            if isinstance(existing, str) or not isinstance(existing, (list, tuple)):
                existing = [existing]
            if isinstance(value, str):
                value = [value]
            merged[key] = [*existing, *value]
        else:
            merged[key] = value
    return merged
