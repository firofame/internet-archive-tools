from pathlib import Path

import pytest

from internet_archive_tools.config import load_metadata, merge_metadata


def test_load_metadata_none() -> None:
    assert load_metadata(None) == {}


def test_load_metadata_requires_table(tmp_path: Path) -> None:
    path = tmp_path / "m.toml"
    path.write_text('title = "x"\n', encoding="utf-8")
    with pytest.raises(ValueError, match=r"\[metadata\]"):
        load_metadata(path)


def test_merge_metadata_skips_none_and_appends_subjects() -> None:
    merged = merge_metadata({"title": "a", "subject": "x"}, {"title": None, "subject": ["y"]})
    assert merged == {"title": "a", "subject": ["x", "y"]}


def test_merge_metadata_empty_subject_override_never_wipes() -> None:
    # --subject is absent (None) on the CLI path, but an explicit empty
    # override must not wipe subjects from a --metadata file either.
    assert merge_metadata({"subject": ["a", "b"]}, {"subject": []}) == {"subject": ["a", "b"]}
    assert merge_metadata({"subject": ["a", "b"]}, {"subject": None}) == {"subject": ["a", "b"]}


def test_merge_metadata_string_subject_is_not_splatted_into_chars() -> None:
    assert merge_metadata({"subject": ["a"]}, {"subject": "xy"}) == {"subject": ["a", "xy"]}
    assert merge_metadata({}, {"subject": "xy"}) == {"subject": ["xy"]}


def test_merge_metadata_none_existing_subject_does_not_crash() -> None:
    assert merge_metadata({"subject": None}, {"subject": ["y"]}) == {"subject": ["y"]}


def test_load_metadata_requires_dict_table(tmp_path: Path) -> None:
    path = tmp_path / "m.toml"
    path.write_text('metadata = "not-a-table"\n', encoding="utf-8")
    with pytest.raises(ValueError, match=r"\[metadata\]"):
        load_metadata(path)


def test_load_metadata_empty_file(tmp_path: Path) -> None:
    path = tmp_path / "m.toml"
    path.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match=r"\[metadata\]"):
        load_metadata(path)
