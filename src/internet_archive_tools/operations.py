from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from internet_archive_tools.files import build_upload_file_map, normalize_prefix


class ArchiveError(RuntimeError):
    """A user-facing error from an Internet Archive operation."""


def _credentials() -> tuple[str | None, str | None]:
    return os.environ.get("IA_ACCESS_KEY"), os.environ.get("IA_SECRET_KEY")


def _require_credentials(action: str) -> tuple[str, str]:
    access_key, secret_key = _credentials()
    if not access_key or not secret_key:
        raise ArchiveError(f"IA_ACCESS_KEY and IA_SECRET_KEY are required for {action}")
    return access_key, secret_key


def is_system_file(identifier: str, name: str) -> bool:
    """Return True for files Archive.org manages itself and that must never be deleted."""
    if name.startswith("history/") or name == "__ia_thumb.jpg":
        return True
    system_suffixes = (
        "_meta.xml",
        "_files.xml",
        "_meta.sqlite",
        "_reviews.xml",
        "_archive.torrent",
    )
    return any(name == f"{identifier}{suffix}" for suffix in system_suffixes)


def _get_existing_item(identifier: str) -> Any:
    from internetarchive import get_item

    item = get_item(identifier)
    if not getattr(item, "exists", True):
        raise ArchiveError(f"item not found: {identifier}")
    if getattr(item, "is_dark", False):
        raise ArchiveError(f"item is dark (not publicly accessible): {identifier}")
    return item


def _check_responses(responses: Iterable[Any], action: str) -> None:
    failures = []
    for response in responses or []:
        status = getattr(response, "status_code", None)
        # internetarchive returns an empty Response (status None) for skipped files.
        if status is not None and status >= 400:
            url = getattr(getattr(response, "request", None), "url", "") or ""
            failures.append(f"HTTP {status} {url}".strip())
    if failures:
        raise ArchiveError(f"{action} failed for {len(failures)} file(s): " + "; ".join(failures))


def find_remote_orphans(identifier: str, local_names: Iterable[str]) -> list[str]:
    """Return original remote files that are not in ``local_names`` (excluding system files)."""
    item = _get_existing_item(identifier)
    local = set(local_names)
    return sorted(
        file.name
        for file in item.get_files()
        if getattr(file, "source", "original") == "original"
        and file.name not in local
        and not is_system_file(identifier, file.name)
    )


def upload_directory(
    *,
    identifier: str,
    source_dir: Path,
    metadata: dict[str, object],
    sync_delete: bool,
) -> list[str]:
    """Upload ``source_dir``; with ``sync_delete`` also delete remote orphans.

    Returns the names of remote files deleted by ``sync_delete``.
    """
    from internetarchive import upload

    files = build_upload_file_map(source_dir)
    if not files:
        raise ArchiveError(f"no uploadable files found in {source_dir}")

    if sync_delete:
        # Fail fast before uploading anything if a sync delete can't be completed.
        _require_credentials("--sync-delete")

    access_key, secret_key = _credentials()
    responses = upload(
        identifier,
        files,
        metadata=metadata,
        access_key=access_key,
        secret_key=secret_key,
        verbose=True,
        # NOTE: internetarchive's ``delete`` removes the *local* file after upload.
        # Never pass it; remote sync deletion is handled explicitly below.
        delete=False,
        retries=3,
        retries_sleep=10,
        checksum=True,
        request_kwargs={"timeout": 600},
    )
    _check_responses(responses, "upload")

    if not sync_delete:
        return []

    orphans = find_remote_orphans(identifier, files)
    if orphans:
        _delete_files(identifier, orphans)
    return orphans


def _normalize_extensions(extensions: Iterable[str]) -> tuple[str, ...]:
    normalized = []
    for extension in extensions:
        extension = extension.strip().lower()
        if not extension:
            continue
        normalized.append(extension if extension.startswith(".") else f".{extension}")
    if not normalized:
        raise ArchiveError("at least one non-empty --extension is required")
    return tuple(dict.fromkeys(normalized))


def download_matching_files(
    *,
    identifier: str,
    destination: Path,
    prefix: str,
    extensions: tuple[str, ...],
) -> list[str]:
    from internetarchive import download

    normalized_extensions = _normalize_extensions(extensions)
    normalized_prefix = normalize_prefix(prefix)
    item = _get_existing_item(identifier)
    files = sorted(
        file.name
        for file in item.get_files()
        if file.name.startswith(normalized_prefix)
        and file.name.lower().endswith(normalized_extensions)
    )
    if not files:
        return []

    destination.mkdir(parents=True, exist_ok=True)
    errors = download(
        identifier,
        files=files,
        destdir=str(destination),
        verbose=True,
        retries=3,
        ignore_errors=True,
    )
    failed = [name for name in errors or [] if isinstance(name, str)]
    if failed:
        raise ArchiveError(f"failed to download {len(failed)} file(s): " + ", ".join(failed))
    return files


def find_matching_files(*, identifier: str, prefix: str) -> list[str]:
    normalized_prefix = normalize_prefix(prefix)
    if not normalized_prefix:
        raise ArchiveError("refusing to match every file: --prefix must not be empty")
    item = _get_existing_item(identifier)
    return sorted(
        file.name
        for file in item.get_files()
        if file.name.startswith(normalized_prefix) and not is_system_file(identifier, file.name)
    )


def _delete_files(identifier: str, files: list[str]) -> None:
    from internetarchive import delete

    access_key, secret_key = _require_credentials("delete")
    responses = delete(
        identifier,
        files=files,
        access_key=access_key,
        secret_key=secret_key,
        verbose=True,
    )
    _check_responses(responses, "delete")


def delete_matching_files(*, identifier: str, prefix: str, dry_run: bool = False) -> list[str]:
    if not dry_run:
        _require_credentials("delete")
    files = find_matching_files(identifier=identifier, prefix=prefix)
    if files and not dry_run:
        _delete_files(identifier, files)
    return files
