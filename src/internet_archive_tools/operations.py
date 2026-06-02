from __future__ import annotations

import os
from pathlib import Path

from internet_archive_tools.files import build_upload_file_map, normalize_prefix


def _credentials() -> tuple[str | None, str | None]:
    return os.environ.get("IA_ACCESS_KEY"), os.environ.get("IA_SECRET_KEY")


def upload_directory(
    *,
    identifier: str,
    source_dir: Path,
    metadata: dict[str, object],
    sync_delete: bool,
) -> None:
    from internetarchive import upload

    files = build_upload_file_map(source_dir)
    if not files:
        raise RuntimeError(f"no uploadable files found in {source_dir}")

    access_key, secret_key = _credentials()
    upload(
        identifier,
        files,
        metadata=metadata,
        access_key=access_key,
        secret_key=secret_key,
        verbose=True,
        delete=sync_delete,
        retries=3,
        retries_sleep=10,
        checksum=True,
        request_kwargs={"timeout": 600},
    )


def download_matching_files(
    *,
    identifier: str,
    destination: Path,
    prefix: str,
    extensions: tuple[str, ...],
) -> list[str]:
    from internetarchive import download, get_item

    normalized_prefix = normalize_prefix(prefix)
    item = get_item(identifier)
    files = [
        file.name
        for file in item.get_files()
        if file.name.startswith(normalized_prefix) and file.name.endswith(extensions)
    ]
    if not files:
        return []

    destination.mkdir(parents=True, exist_ok=True)
    download(identifier, files=files, destdir=str(destination), verbose=True, retries=3)
    return files


def delete_matching_files(*, identifier: str, prefix: str) -> list[str]:
    from internetarchive import delete, get_item

    access_key, secret_key = _credentials()
    if not access_key or not secret_key:
        raise RuntimeError("IA_ACCESS_KEY and IA_SECRET_KEY are required for delete")

    normalized_prefix = normalize_prefix(prefix)
    item = get_item(identifier)
    files = [file.name for file in item.get_files() if file.name.startswith(normalized_prefix)]
    if not files:
        return []

    delete(
        identifier,
        files=files,
        access_key=access_key,
        secret_key=secret_key,
        verbose=True,
    )
    return files
