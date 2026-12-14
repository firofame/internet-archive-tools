from __future__ import annotations

import socket
from dataclasses import dataclass, field
from typing import Any

import internetarchive
import pytest


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Guarantee tests never reach archive.org (or anything else)."""

    def guard(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("network access attempted during tests")

    monkeypatch.setattr(socket.socket, "connect", guard)
    monkeypatch.setattr(socket, "create_connection", guard)


@pytest.fixture(autouse=True)
def _clean_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("IA_ACCESS_KEY", raising=False)
    monkeypatch.delenv("IA_SECRET_KEY", raising=False)


@pytest.fixture
def credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("IA_ACCESS_KEY", "access")
    monkeypatch.setenv("IA_SECRET_KEY", "secret")


@dataclass
class FakeFile:
    name: str
    source: str = "original"


@dataclass
class FakeItem:
    files: list[FakeFile]
    exists: bool = True
    is_dark: bool = False

    def get_files(self) -> list[FakeFile]:
        return list(self.files)


@dataclass
class FakeResponse:
    status_code: int | None = 200


@dataclass
class FakeArchive:
    """Records calls to the mocked internetarchive write/read API."""

    item: FakeItem
    upload_calls: list[dict[str, Any]] = field(default_factory=list)
    download_calls: list[dict[str, Any]] = field(default_factory=list)
    delete_calls: list[dict[str, Any]] = field(default_factory=list)
    upload_responses: list[FakeResponse] = field(default_factory=lambda: [FakeResponse()])
    delete_responses: list[FakeResponse] = field(default_factory=lambda: [FakeResponse()])
    download_errors: list[str] = field(default_factory=list)


@pytest.fixture
def archive(monkeypatch: pytest.MonkeyPatch) -> FakeArchive:
    fake = FakeArchive(
        item=FakeItem(
            [
                FakeFile("Malayalam_Chapters/01.md"),
                FakeFile("Malayalam_Chapters/02.TXT"),
                FakeFile("Malayalam_Chapters/cover.jpg"),
                FakeFile("Malayalam_Chapters/01.mp3.png", source="derivative"),
                FakeFile("Other/03.md"),
                FakeFile("item_meta.xml"),
                FakeFile("item_files.xml"),
                FakeFile("__ia_thumb.jpg"),
            ]
        )
    )

    def get_item(identifier: str, **kwargs: Any) -> FakeItem:
        return fake.item

    def upload(identifier: str, files: Any, **kwargs: Any) -> list[FakeResponse]:
        fake.upload_calls.append({"identifier": identifier, "files": files, **kwargs})
        return fake.upload_responses

    def download(identifier: str, **kwargs: Any) -> list[str]:
        fake.download_calls.append({"identifier": identifier, **kwargs})
        return fake.download_errors

    def delete(identifier: str, **kwargs: Any) -> list[FakeResponse]:
        fake.delete_calls.append({"identifier": identifier, **kwargs})
        return fake.delete_responses

    monkeypatch.setattr(internetarchive, "get_item", get_item)
    monkeypatch.setattr(internetarchive, "upload", upload)
    monkeypatch.setattr(internetarchive, "download", download)
    monkeypatch.setattr(internetarchive, "delete", delete)
    return fake
