from __future__ import annotations

import argparse
import datetime as dt
import sys
import tomllib
from pathlib import Path

from internet_archive_tools.config import load_metadata, merge_metadata
from internet_archive_tools.operations import (
    ArchiveError,
    delete_matching_files,
    download_matching_files,
    upload_directory,
)

DEFAULT_EXTENSIONS = (".md", ".txt")
UPLOAD_DEFAULTS = {"collection": "opensource_audio", "mediatype": "audio"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ia-archive",
        description="Upload, download, and delete selected files on Internet Archive items.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    upload = subparsers.add_parser("upload", help="Upload a local directory to an item.")
    upload.add_argument("identifier", help="Archive.org item identifier.")
    upload.add_argument("source_dir", type=Path, help="Directory to upload.")
    upload.add_argument(
        "--metadata",
        type=Path,
        help="TOML file containing a [metadata] table for Archive.org.",
    )
    upload.add_argument("--collection", help="Default: opensource_audio.")
    upload.add_argument("--mediatype", help="Default: audio.")
    upload.add_argument("--title")
    upload.add_argument("--creator")
    upload.add_argument("--description")
    upload.add_argument("--language")
    upload.add_argument("--date", help="Default: the current year.")
    upload.add_argument("--subject", action="append", default=[])
    upload.add_argument(
        "--sync-delete",
        action="store_true",
        help="After uploading, delete remote original files not present locally (needs --yes).",
    )
    upload.add_argument("--yes", action="store_true", help="Confirm --sync-delete.")
    upload.set_defaults(func=_upload)

    download = subparsers.add_parser("download", help="Download matching files from an item.")
    download.add_argument("identifier", help="Archive.org item identifier.")
    download.add_argument("destination", type=Path, help="Destination directory.")
    download.add_argument("--prefix", default="Malayalam_Chapters")
    download.add_argument(
        "--extension",
        action="append",
        help=f"File extension to download; repeatable. Default: {' '.join(DEFAULT_EXTENSIONS)}.",
    )
    download.set_defaults(func=_download)

    delete = subparsers.add_parser("delete", help="Delete files under a remote prefix.")
    delete.add_argument("identifier", help="Archive.org item identifier.")
    delete.add_argument("--prefix", default="Malayalam_Chapters")
    delete.add_argument("--yes", action="store_true", help="Confirm the destructive operation.")
    delete.add_argument(
        "--dry-run", action="store_true", help="List the files that would be deleted."
    )
    delete.set_defaults(func=_delete)

    return parser


def _upload(args: argparse.Namespace) -> int:
    if args.sync_delete and not args.yes:
        print("Refusing to --sync-delete without --yes.", file=sys.stderr)
        return 2

    metadata = merge_metadata(
        {**UPLOAD_DEFAULTS, "date": str(dt.date.today().year)},
        load_metadata(args.metadata),
    )
    metadata = merge_metadata(
        metadata,
        {
            "collection": args.collection,
            "mediatype": args.mediatype,
            "title": args.title,
            "creator": args.creator,
            "description": args.description,
            "language": args.language,
            "date": args.date,
            "subject": args.subject,
        },
    )
    deleted = upload_directory(
        identifier=args.identifier,
        source_dir=args.source_dir,
        metadata=metadata,
        sync_delete=args.sync_delete,
    )
    for name in deleted:
        print(f"Deleted remote file not present locally: {name}")
    print(f"Upload complete: https://archive.org/details/{args.identifier}")
    return 0


def _download(args: argparse.Namespace) -> int:
    extensions = tuple(args.extension or DEFAULT_EXTENSIONS)
    files = download_matching_files(
        identifier=args.identifier,
        destination=args.destination,
        prefix=args.prefix,
        extensions=extensions,
    )
    if not files:
        print("No matching files found.")
        return 1

    print(f"Downloaded {len(files)} file(s) into {args.destination.resolve()}")
    return 0


def _delete(args: argparse.Namespace) -> int:
    if not args.yes and not args.dry_run:
        print("Refusing to delete without --yes (or use --dry-run).", file=sys.stderr)
        return 2

    files = delete_matching_files(
        identifier=args.identifier, prefix=args.prefix, dry_run=args.dry_run
    )
    if not files:
        print("No matching files found.")
        return 0

    if args.dry_run:
        for name in files:
            print(name)
        print(f"Would delete {len(files)} file(s) (dry run).")
        return 0

    print(f"Deleted {len(files)} file(s) from https://archive.org/details/{args.identifier}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
    except (ArchiveError, OSError, ValueError, tomllib.TOMLDecodeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except Exception as error:  # network/library errors (e.g. requests.HTTPError)
        print(f"Error: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
