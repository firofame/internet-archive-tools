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
