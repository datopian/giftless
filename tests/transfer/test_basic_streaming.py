"""Tests for the basic_streaming transfer adapter views."""
from collections.abc import Generator, Iterator
from pathlib import Path
from typing import IO

import pytest
from flask import Request
from flask.ctx import AppContext
from flask.testing import FlaskClient
from werkzeug.test import TestResponse
from werkzeug.wsgi import FileWrapper

from giftless.auth import authentication
from giftless.auth.identity import DefaultIdentity, Identity, Permission
from giftless.storage.local_storage import LocalStorage

OBJECT_URL = "/myorg/myrepo.git/info/lfs/objects/storage/12345678"
CONTENT = b"line 1\nline 2\n\x00\xff\n" * 1000 + b"last line"


@pytest.fixture
def _authz_myrepo(app_context: AppContext) -> Generator:
    identity = DefaultIdentity()
    identity.allow("myorg", "myrepo", Permission.all())

    def authenticate(request: Request) -> Identity:
        return identity

    try:
        authentication.push_authenticator(authenticate)
        yield
    finally:
        authentication.init_authenticators(reload=True)


@pytest.fixture
def _stored_object(storage_path: str) -> None:
    repo_path = Path(storage_path) / "myorg" / "myrepo"
    repo_path.mkdir(parents=True)
    (repo_path / "12345678").write_bytes(CONTENT)


def get_object(
    test_client: FlaskClient, wrapped_files: list[IO[bytes]]
) -> TestResponse:
    """Download the test object, recording what the server's
    wsgi.file_wrapper was asked to wrap.
    """

    def file_wrapper(file: IO[bytes], buffer_size: int = 8192) -> FileWrapper:
        wrapped_files.append(file)
        return FileWrapper(file, buffer_size)

    return test_client.get(
        OBJECT_URL,
        environ_overrides={"wsgi.file_wrapper": file_wrapper},
        buffered=True,
    )


@pytest.mark.usefixtures("_authz_myrepo", "_stored_object")
def test_download_uses_server_file_wrapper(test_client: FlaskClient) -> None:
    wrapped_files: list[IO[bytes]] = []
    response = get_object(test_client, wrapped_files)

    assert response.status_code == 200
    assert response.data == CONTENT
    assert response.content_length == len(CONTENT)
    assert len(wrapped_files) == 1


@pytest.mark.usefixtures("_authz_myrepo", "_stored_object")
def test_download_passes_other_iterables_through(
    test_client: FlaskClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def chunked_get(*_: object) -> Iterator[bytes]:
        return iter([CONTENT[:10], CONTENT[10:]])

    monkeypatch.setattr(LocalStorage, "get", chunked_get)
    wrapped_files: list[IO[bytes]] = []
    response = get_object(test_client, wrapped_files)

    assert response.status_code == 200
    assert response.data == CONTENT
    assert response.content_length == len(CONTENT)
    assert wrapped_files == []
