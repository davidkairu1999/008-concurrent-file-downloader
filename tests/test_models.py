import json
import os

import pytest

from file_downloader.models import (
    MAX_MANIFEST_BYTES,
    DownloadError,
    load_manifest,
    validate_entries,
    validate_filename,
    validate_url,
)


def item(**updates):
    return {
        "url": "https://example.com/file?private=never-publish",
        "filename": "sample.txt",
        **updates,
    }


@pytest.mark.parametrize(
    "name",
    [
        "",
        "../x",
        "/x",
        "x/y",
        "x\\y",
        ".hidden",
        "a" * 121,
        "CON",
        "NUL.txt",
        "COM1.bin",
        "bad.",
        "é.txt",
        "line\nname",
    ],
)
def test_unsafe_names(name):
    with pytest.raises(DownloadError):
        validate_filename(name)


def test_names_and_checksum():
    data = validate_entries(
        {"downloads": [item(filename="safe-Name_1.txt", sha256="AB" * 32)]}
    )
    assert data[0].sha256 == "ab" * 32


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com/file",
        "ftp://example.com/file",
        "file:///etc/passwd",
        "https://user:secret@example.com/x",
        "https://user@example.com/x",
        "https://example.com/#fragment",
        "https:///missing",
        "https://example.com:0/a",
        "https://example.com:99999/a",
        "https://example.com/with space",
        "https://example.com/\n",
        "https://example.com\\evil",
        "https://[broken/x",
        "https://é.example/x",
        "https://bad..example/x",
        "https://example.com/" + "a" * 2048,
    ],
)
def test_unsafe_urls(url):
    with pytest.raises(DownloadError):
        validate_url(url)


@pytest.mark.parametrize(
    "url",
    ["http://127.0.0.1:8080/fixture", "http://[::1]/fixture", "http://127.0.0.2/a"],
)
def test_loopback_requires_explicit_flag(url):
    with pytest.raises(DownloadError):
        validate_url(url)
    assert validate_url(url, allow_loopback_http=True) == url


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost/a",
        "http://192.168.1.1/a",
        "http://0.0.0.0/a",
        "http://example.com/a",
    ],
)
def test_http_flag_cannot_authorize_nonliteral_loopback(url):
    with pytest.raises(DownloadError):
        validate_url(url, allow_loopback_http=True)


@pytest.mark.parametrize(
    "data",
    [
        [],
        {},
        {"downloads": []},
        {"downloads": [item()] * 21},
        {"downloads": [None]},
        {"downloads": [{"url": "https://example.com"}]},
        {"downloads": [item(extra=True)]},
        {"downloads": [item(sha256="x" * 64)]},
        {"downloads": [item(sha256=123)]},
        {"downloads": [item(), item(filename="SAMPLE.TXT")]},
    ],
)
def test_invalid_manifest_schema(data):
    with pytest.raises(DownloadError):
        validate_entries(data)


def test_read_manifest_and_preserve(tmp_path):
    manifest = tmp_path / "manifest.json"
    raw = json.dumps({"downloads": [item()]}).encode()
    manifest.write_bytes(raw)
    assert load_manifest(manifest)[0].filename == "sample.txt"
    assert manifest.read_bytes() == raw


@pytest.mark.parametrize(
    "raw",
    [
        b"not-json",
        b"\xff",
        b'{"downloads":NaN}',
        b'{"downloads":[],"downloads":[]}',
        b"[" * 2000,
        b" " * (MAX_MANIFEST_BYTES + 1),
    ],
)
def test_bad_manifest_files(tmp_path, raw):
    path = tmp_path / "manifest.json"
    path.write_bytes(raw)
    with pytest.raises(DownloadError):
        load_manifest(path)


@pytest.mark.parametrize(
    "kind", ["missing", "directory", "symlink", "hardlink", "fifo"]
)
def test_manifest_unsafe_entries(tmp_path, kind):
    target = tmp_path / "manifest.json"
    source = tmp_path / "source.json"
    source.write_text(json.dumps({"downloads": [item()]}))
    if kind == "directory":
        target.mkdir()
    elif kind == "symlink":
        target.symlink_to(source)
    elif kind == "hardlink":
        os.link(source, target)
    elif kind == "fifo":
        os.mkfifo(target)
    with pytest.raises(DownloadError):
        load_manifest(target)
