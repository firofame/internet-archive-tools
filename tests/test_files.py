from pathlib import Path

import pytest

from internet_archive_tools.files import build_upload_file_map, normalize_prefix, safe_component


def test_safe_component_truncates_utf8_without_breaking_extension() -> None:
    name = f"{'അ' * 100}.txt"

    result = safe_component(name, max_bytes=40)

    assert result.endswith(".txt")
    assert len(result.encode("utf-8")) <= 40


def test_build_upload_file_map_excludes_debug_directory(tmp_path: Path) -> None:
    keep = tmp_path / "Malayalam_Chapters" / "chapter.md"
    skip = tmp_path / "debug" / "trace.txt"
    keep.parent.mkdir()
    skip.parent.mkdir()
    keep.write_text("chapter", encoding="utf-8")
    skip.write_text("debug", encoding="utf-8")

    result = build_upload_file_map(tmp_path)

    assert result == {"Malayalam_Chapters/chapter.md": str(keep)}


def test_normalize_prefix() -> None:
    assert normalize_prefix("Malayalam_Chapters") == "Malayalam_Chapters/"
    assert normalize_prefix("Malayalam_Chapters/") == "Malayalam_Chapters/"
    assert normalize_prefix("") == ""


def test_normalize_prefix_strips_slashes_and_whitespace() -> None:
    assert normalize_prefix("/a/b/") == "a/b/"
    assert normalize_prefix(" / ") == ""


def test_safe_component_keeps_short_names() -> None:
    assert safe_component("chapter.md") == "chapter.md"


def test_build_upload_file_map_missing_dir(tmp_path: Path) -> None:
    import pytest

    with pytest.raises(FileNotFoundError):
        build_upload_file_map(tmp_path / "missing")


def test_safe_component_overlong_extension_keeps_basename(tmp_path: Path) -> None:
    name = "chapter." + "x" * 300

    result = safe_component(name)

    assert len(result.encode("utf-8")) <= 225
    assert result.startswith("chapter")
    result.encode("utf-8").decode("utf-8")  # must stay valid UTF-8


def test_build_upload_file_map_skips_symlinked_directories(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("s", encoding="utf-8")
    src = tmp_path / "src"
    src.mkdir()
    (src / "ok.md").write_text("ok", encoding="utf-8")
    try:
        (src / "linkdir").symlink_to(outside, target_is_directory=True)
        (src / "linkfile.md").symlink_to(outside / "secret.txt")
        (src / "broken.md").symlink_to(outside / "missing.txt")
    except OSError:
        pytest.skip("symlinks not available")

    result = build_upload_file_map(src)

    # Linked-in files upload; files reached through a linked directory do not
    # (so --sync-delete can never remove files outside the source tree).
    assert "ok.md" in result
    assert "linkfile.md" in result
    assert "broken.md" not in result
    assert not any("secret" in name for name in result)


def test_build_upload_file_map_excludes_nested_excluded_parts(tmp_path: Path) -> None:
    keep = tmp_path / "chapters" / "one.md"
    skip_git = tmp_path / "chapters" / ".git" / "config"
    skip_named = tmp_path / "debug"
    keep.parent.mkdir(parents=True)
    skip_git.parent.mkdir(parents=True)
    keep.write_text("one", encoding="utf-8")
    skip_git.write_text("x", encoding="utf-8")
    skip_named.write_text("x", encoding="utf-8")

    result = build_upload_file_map(tmp_path)

    assert result == {"chapters/one.md": str(keep)}


def test_build_upload_file_map_rejects_truncation_collisions(tmp_path: Path) -> None:
    base = "a" * 240
    (tmp_path / f"{base}1.txt").write_text("one", encoding="utf-8")
    (tmp_path / f"{base}2.txt").write_text("two", encoding="utf-8")

    with pytest.raises(ValueError, match="collision"):
        build_upload_file_map(tmp_path)
