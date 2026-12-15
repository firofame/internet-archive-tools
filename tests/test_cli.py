from __future__ import annotations

from pathlib import Path

import pytest
from conftest import FakeArchive, FakeFile, FakeResponse

from internet_archive_tools.cli import main


@pytest.fixture
def source_dir(tmp_path: Path) -> Path:
    root = tmp_path / "src"
    (root / "Malayalam_Chapters").mkdir(parents=True)
    (root / "Malayalam_Chapters" / "01.md").write_text("one", encoding="utf-8")
    return root


# --- upload -----------------------------------------------------------------


def test_upload_never_deletes_local_files(archive: FakeArchive, source_dir: Path) -> None:
    assert main(["upload", "item", str(source_dir)]) == 0

    (call,) = archive.upload_calls
    assert call["delete"] is False
    assert call["files"] == {
        "Malayalam_Chapters/01.md": str(source_dir / "Malayalam_Chapters" / "01.md")
    }
    assert archive.delete_calls == []


def test_upload_metadata_file_not_overridden_by_cli_defaults(
    archive: FakeArchive, source_dir: Path, tmp_path: Path
) -> None:
    meta = tmp_path / "meta.toml"
    meta.write_text(
        '[metadata]\ncollection = "mine"\ndate = "1999"\nsubject = ["a"]\n', encoding="utf-8"
    )

    assert main(["upload", "item", str(source_dir), "--metadata", str(meta), "--subject", "b"]) == 0

    metadata = archive.upload_calls[0]["metadata"]
    assert metadata["collection"] == "mine"
    assert metadata["date"] == "1999"
    assert metadata["mediatype"] == "audio"
    assert metadata["subject"] == ["a", "b"]


def test_upload_without_subject_flag_keeps_metadata_subjects(
    archive: FakeArchive, source_dir: Path, tmp_path: Path
) -> None:
    meta = tmp_path / "meta.toml"
    meta.write_text('[metadata]\nsubject = ["a", "b"]\n', encoding="utf-8")

    assert main(["upload", "item", str(source_dir), "--metadata", str(meta)]) == 0

    assert archive.upload_calls[0]["metadata"]["subject"] == ["a", "b"]


def test_upload_cli_flags_override_metadata_file(
    archive: FakeArchive, source_dir: Path, tmp_path: Path
) -> None:
    meta = tmp_path / "meta.toml"
    meta.write_text('[metadata]\ncollection = "mine"\n', encoding="utf-8")

    main(["upload", "item", str(source_dir), "--metadata", str(meta), "--collection", "cli"])

    assert archive.upload_calls[0]["metadata"]["collection"] == "cli"


def test_upload_reports_http_failures(
    archive: FakeArchive, source_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    archive.upload_responses = [FakeResponse(200), FakeResponse(503)]

    assert main(["upload", "item", str(source_dir)]) == 1
    assert "upload failed for 1 file(s)" in capsys.readouterr().err


def test_upload_skipped_files_are_not_failures(archive: FakeArchive, source_dir: Path) -> None:
    archive.upload_responses = [FakeResponse(None)]

    assert main(["upload", "item", str(source_dir)]) == 0


def test_upload_empty_directory(
    archive: FakeArchive, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["upload", "item", str(tmp_path)]) == 1
    assert "no uploadable files" in capsys.readouterr().err
    assert archive.upload_calls == []


def test_upload_missing_directory(archive: FakeArchive, tmp_path: Path) -> None:
    assert main(["upload", "item", str(tmp_path / "nope")]) == 1
    assert archive.upload_calls == []


def test_upload_missing_metadata_file(
    archive: FakeArchive, source_dir: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["upload", "item", str(source_dir), "--metadata", str(tmp_path / "x.toml")]) == 1
    assert "x.toml" in capsys.readouterr().err
    assert archive.upload_calls == []


def test_upload_invalid_metadata_toml(
    archive: FakeArchive, source_dir: Path, tmp_path: Path
) -> None:
    meta = tmp_path / "meta.toml"
    meta.write_text("not = [valid", encoding="utf-8")

    assert main(["upload", "item", str(source_dir), "--metadata", str(meta)]) == 1
    assert archive.upload_calls == []


def test_sync_delete_deletes_local_files_after_upload(
    archive: FakeArchive, source_dir: Path
) -> None:
    assert main(["upload", "item", str(source_dir), "--sync-delete"]) == 0
    assert archive.upload_calls[0]["delete"] is True
    assert archive.delete_calls == []


def test_upload_keeps_local_files_by_default(archive: FakeArchive, source_dir: Path) -> None:
    assert main(["upload", "item", str(source_dir)]) == 0
    assert archive.upload_calls[0]["delete"] is False


# --- download ---------------------------------------------------------------


def test_download_default_extensions_case_insensitive(archive: FakeArchive, tmp_path: Path) -> None:
    assert main(["download", "item", str(tmp_path / "out")]) == 0

    (call,) = archive.download_calls
    assert call["files"] == ["Malayalam_Chapters/01.md", "Malayalam_Chapters/02.TXT"]
    assert (tmp_path / "out").is_dir()


def test_download_reports_item_directory(
    archive: FakeArchive, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["download", "item", str(tmp_path)]) == 0

    assert f"into {(tmp_path / 'item').resolve()}" in capsys.readouterr().out


def test_download_extension_flag_replaces_defaults(archive: FakeArchive, tmp_path: Path) -> None:
    assert main(["download", "item", str(tmp_path), "--extension", "jpg"]) == 0

    assert archive.download_calls[0]["files"] == ["Malayalam_Chapters/cover.jpg"]


def test_download_prefix_with_slashes(archive: FakeArchive, tmp_path: Path) -> None:
    assert main(["download", "item", str(tmp_path), "--prefix", "/Other/"]) == 0

    assert archive.download_calls[0]["files"] == ["Other/03.md"]


def test_download_no_matches(archive: FakeArchive, tmp_path: Path) -> None:
    assert main(["download", "item", str(tmp_path / "out"), "--prefix", "Nope"]) == 1
    assert archive.download_calls == []
    assert not (tmp_path / "out").exists()


def test_download_reports_failed_files(
    archive: FakeArchive, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    archive.download_errors = ["Malayalam_Chapters/01.md"]

    assert main(["download", "item", str(tmp_path)]) == 1
    assert "failed to download 1 file(s)" in capsys.readouterr().err


def test_download_missing_item(
    archive: FakeArchive, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    archive.item.exists = False

    assert main(["download", "missing", str(tmp_path)]) == 1
    assert "item not found: missing" in capsys.readouterr().err


def test_download_dark_item(archive: FakeArchive, tmp_path: Path) -> None:
    archive.item.is_dark = True

    assert main(["download", "item", str(tmp_path)]) == 1


# --- delete -----------------------------------------------------------------


def test_delete_requires_yes(archive: FakeArchive, credentials: None) -> None:
    assert main(["delete", "item"]) == 2
    assert archive.delete_calls == []


def test_delete_requires_credentials(
    archive: FakeArchive, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["delete", "item", "--yes"]) == 1
    assert "IA_ACCESS_KEY" in capsys.readouterr().err
    assert archive.delete_calls == []


def test_delete_prefix(archive: FakeArchive, credentials: None) -> None:
    assert main(["delete", "item", "--prefix", "Other", "--yes"]) == 0

    (call,) = archive.delete_calls
    assert call["files"] == ["Other/03.md"]
    assert call["access_key"] == "access"
    assert call["secret_key"] == "secret"


@pytest.mark.parametrize("prefix", ["", "/", "  "])
def test_delete_refuses_empty_prefix(archive: FakeArchive, credentials: None, prefix: str) -> None:
    assert main(["delete", "item", "--prefix", prefix, "--yes"]) == 1
    assert archive.delete_calls == []


def test_delete_never_targets_system_files(archive: FakeArchive, credentials: None) -> None:
    archive.item.files.append(FakeFile("history/files/old.md"))

    assert main(["delete", "item", "--prefix", "history", "--yes"]) == 0
    assert archive.delete_calls == []


def test_delete_dry_run_needs_no_credentials(
    archive: FakeArchive, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["delete", "item", "--prefix", "Other", "--dry-run"]) == 0

    out = capsys.readouterr().out
    assert "Other/03.md" in out
    assert "Would delete 1 file(s)" in out
    assert archive.delete_calls == []


def test_delete_reports_http_failures(
    archive: FakeArchive, credentials: None, capsys: pytest.CaptureFixture[str]
) -> None:
    archive.delete_responses = [FakeResponse(403)]

    assert main(["delete", "item", "--prefix", "Other", "--yes"]) == 1
    assert "delete failed" in capsys.readouterr().err


def test_unexpected_library_error_is_reported(
    archive: FakeArchive, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    import internetarchive

    def boom(*args, **kwargs):
        raise ConnectionError("network down")

    monkeypatch.setattr(internetarchive, "get_item", boom)

    assert main(["download", "item", str(tmp_path)]) == 1
    assert "network down" in capsys.readouterr().err


def test_upload_metadata_string_subject_and_cli_date(
    archive: FakeArchive, source_dir: Path, tmp_path: Path
) -> None:
    meta = tmp_path / "meta.toml"
    meta.write_text('[metadata]\nsubject = "solo"\ndate = "1999"\n', encoding="utf-8")

    assert (
        main(
            [
                "upload",
                "item",
                str(source_dir),
                "--metadata",
                str(meta),
                "--subject",
                "extra",
                "--date",
                "2001",
            ]
        )
        == 0
    )

    metadata = archive.upload_calls[0]["metadata"]
    assert metadata["subject"] == ["solo", "extra"]
    assert metadata["date"] == "2001"


def test_upload_response_without_status_code_is_not_a_failure(
    archive: FakeArchive, source_dir: Path
) -> None:
    from types import SimpleNamespace

    archive.upload_responses = [SimpleNamespace()]  # no status_code attribute

    assert main(["upload", "item", str(source_dir)]) == 0


def test_download_duplicate_extensions_are_deduplicated(
    archive: FakeArchive, tmp_path: Path
) -> None:
    assert (
        main(
            [
                "download",
                "item",
                str(tmp_path),
                "--extension",
                "MD",
                "--extension",
                ".md",
                "--extension",
                "txt",
            ]
        )
        == 0
    )

    assert archive.download_calls[0]["files"] == [
        "Malayalam_Chapters/01.md",
        "Malayalam_Chapters/02.TXT",
    ]


def test_download_empty_extension_is_an_error(
    archive: FakeArchive, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["download", "item", str(tmp_path), "--extension", ""]) == 1
    assert "extension" in capsys.readouterr().err
    assert archive.download_calls == []


def test_delete_dry_run_wins_over_yes(archive: FakeArchive, credentials: None) -> None:
    assert main(["delete", "item", "--prefix", "Other", "--yes", "--dry-run"]) == 0
    assert archive.delete_calls == []


def test_is_system_file_matching() -> None:
    from internet_archive_tools.operations import is_system_file

    assert is_system_file("item", "item_meta.xml")
    assert is_system_file("item", "item_archive.torrent")
    assert is_system_file("item", "history/anything.md")
    assert is_system_file("item", "__ia_thumb.jpg")
    assert not is_system_file("item", "other_meta.xml")
    assert not is_system_file("item", "Malayalam_Chapters/01.md")


def test_keyboard_interrupt_exit_code(
    archive: FakeArchive, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import internetarchive

    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(internetarchive, "get_item", interrupt)

    assert main(["download", "item", str(tmp_path)]) == 130
