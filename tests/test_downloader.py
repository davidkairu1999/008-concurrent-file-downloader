import hashlib
import http.client
import ssl
import threading
from concurrent.futures import ThreadPoolExecutor
from email.message import Message
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError

import pytest
from conftest import Response

from file_downloader.downloader import CHUNK_BYTES, NoRedirects, download_all
from file_downloader.models import MAX_FILE_BYTES, Download, DownloadError


def one(name="sample.txt", checksum=None):
    return Download("https://example.com/file?token=not-for-output", name, checksum)


def run(tmp_path, response, **kwargs):
    return download_all([one()], tmp_path, opener=lambda *a, **k: response, **kwargs)[0]


def test_streamed_checksum_and_private_publication(tmp_path):
    body = b"x" * (CHUNK_BYTES + 7)
    response = Response(body)
    digest = hashlib.sha256(body).hexdigest()
    times = iter([10.0, 10.25])
    result = download_all(
        [one(checksum=digest)],
        tmp_path,
        opener=lambda *a, **k: response,
        clock=lambda: next(times),
    )[0]
    assert result.status == "success" and result.sha256 == digest
    assert result.elapsed_seconds == 0.25 and result.bytes_received == len(body)
    destination = tmp_path / "sample.txt"
    assert destination.read_bytes() == body
    assert destination.stat().st_mode & 0o777 == 0o600
    assert destination.stat().st_nlink == 1
    assert response.closed and all(
        0 < size <= CHUNK_BYTES for size in response.read_sizes
    )
    assert sorted(p.name for p in tmp_path.iterdir()) == ["sample.txt"]


def test_actual_overlap_and_worker_limit_without_timing_assertions(tmp_path):
    workers = 3
    barrier = threading.Barrier(workers)
    release = threading.Event()
    lock = threading.Lock()
    active = 0
    maximum = 0
    entered = threading.Event()

    class BlockingResponse(Response):
        def __enter__(self):
            nonlocal active, maximum
            with lock:
                active += 1
                maximum = max(maximum, active)
                count = active
            if count == workers:
                entered.set()
            barrier.wait(timeout=5)
            assert release.wait(timeout=5)
            return self

        def __exit__(self, *args):
            nonlocal active
            with lock:
                active -= 1
            return super().__exit__(*args)

    with ThreadPoolExecutor(max_workers=1) as controller:
        future = controller.submit(
            download_all,
            [one(f"file{i}.txt") for i in range(6)],
            tmp_path,
            workers=workers,
            opener=lambda *a, **k: BlockingResponse(),
        )
        assert entered.wait(timeout=5), "Three workers must enter before release"
        assert not future.done()
        release.set()
        results = future.result(timeout=10)
    assert maximum == workers
    assert [r.filename for r in results] == [f"file{i}.txt" for i in range(6)]
    assert all(r.status == "success" for r in results)


def test_order_preserved_despite_reverse_completion(tmp_path):
    second_done = threading.Event()

    class First(Response):
        def read(self, size):
            assert second_done.wait(timeout=5)
            return super().read(size)

    class Second(Response):
        def __exit__(self, *args):
            second_done.set()
            return super().__exit__(*args)

    def opener(request, **kwargs):
        return First() if request.full_url.endswith("first") else Second()

    entries = [
        Download("https://example.com/first", "first.txt"),
        Download("https://example.com/second", "second.txt"),
    ]
    results = download_all(entries, tmp_path, workers=2, opener=opener)
    assert [r.filename for r in results] == ["first.txt", "second.txt"]
    assert all(r.status == "success" for r in results)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"workers": 0},
        {"workers": 9},
        {"workers": True},
        {"max_bytes": 0},
        {"max_bytes": MAX_FILE_BYTES + 1},
        {"max_bytes": False},
        {"timeout": float("nan")},
        {"timeout": 0},
        {"timeout": 61},
    ],
)
def test_options_validate_before_network(tmp_path, kwargs):
    def forbidden(*args, **kw):
        pytest.fail("Network must not run")

    with pytest.raises(DownloadError):
        download_all([one()], tmp_path, opener=forbidden, **kwargs)


@pytest.mark.parametrize("length", [None, "3"])
def test_exact_size_boundary(tmp_path, length):
    assert (
        run(tmp_path, Response(b"abc", length=length), max_bytes=3).status == "success"
    )


@pytest.mark.parametrize("length", [None, "4"])
def test_size_limit_with_and_without_header(tmp_path, length):
    result = run(tmp_path, Response(b"abcd", length=length), max_bytes=3)
    assert result.status == "failed" and "limit" in result.diagnostic
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("length", ["bad", "-1", "+3", "3.0", "9" * 30])
def test_invalid_lengths(tmp_path, length):
    result = run(tmp_path, Response(b"abc", length=length))
    assert result.status == "failed"
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "headers",
    [
        [("Content-Length", "3")],
        [("Transfer-Encoding", "chunked")],
        [("Content-Encoding", "gzip")],
    ],
)
def test_conflicting_headers_and_encoding(tmp_path, headers):
    assert run(tmp_path, Response(b"abc", headers=headers)).status == "failed"
    assert list(tmp_path.iterdir()) == []


def test_incomplete_and_checksum_mismatch_cleanup(tmp_path):
    assert run(tmp_path, Response(b"abc", length="5")).status == "failed"
    results = download_all(
        [one(checksum="0" * 64)], tmp_path, opener=lambda *a, **k: Response(b"abc")
    )
    assert "checksum mismatch" in results[0].diagnostic
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("kind", ["file", "symlink", "case", "directory"])
def test_existing_destinations_preserved(tmp_path, kind):
    target = tmp_path / ("SAMPLE.TXT" if kind == "case" else "sample.txt")
    if kind == "symlink":
        other = tmp_path / "keep.txt"
        other.write_bytes(b"keep")
        target.symlink_to(other)
    elif kind == "directory":
        target.mkdir()
    else:
        target.write_bytes(b"keep")

    def forbidden(*args, **kwargs):
        pytest.fail("Existing destinations must be rejected before networking")

    result = download_all([one()], tmp_path, opener=forbidden)[0]
    assert result.status == "failed" and "exists" in result.diagnostic
    if kind != "directory":
        assert target.read_bytes() == b"keep"


def test_no_clobber_race_and_unsupported_hardlinks(tmp_path, monkeypatch):
    import os

    real_link = os.link

    def race(source, target, **kwargs):
        Path(target).write_bytes(b"another operation")
        return real_link(source, target, **kwargs)

    monkeypatch.setattr("file_downloader.downloader.os.link", race)
    result = run(tmp_path, Response())
    assert result.status == "failed"
    assert (tmp_path / "sample.txt").read_bytes() == b"another operation"
    assert not list(tmp_path.glob(".download-*.part"))


def test_publication_failure_leaves_no_destination(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("Synthetic link support failure")

    monkeypatch.setattr("file_downloader.downloader.os.link", fail)
    assert run(tmp_path, Response()).status == "failed"
    assert list(tmp_path.iterdir()) == []


def test_mixed_failures_preserve_independent_success_and_unrelated_temp(tmp_path):
    unrelated = tmp_path / ".download-unrelated.part"
    unrelated.write_bytes(b"keep")

    def opener(request, **kwargs):
        if request.full_url.endswith("bad"):
            raise TimeoutError("sensitive URL should never appear")
        return Response(b"good")

    results = download_all(
        [
            Download("https://example.com/bad", "bad.txt"),
            Download("https://example.com/good", "good.txt"),
        ],
        tmp_path,
        opener=opener,
    )
    assert [r.status for r in results] == ["failed", "success"]
    assert unrelated.read_bytes() == b"keep"
    assert (tmp_path / "good.txt").read_bytes() == b"good"
    assert "sensitive" not in results[0].diagnostic


@pytest.mark.parametrize(
    "error,expected",
    [
        (URLError(ssl.SSLCertVerificationError("secret")), "TLS"),
        (URLError("secret"), "Network"),
        (http.client.IncompleteRead(b"partial"), "Incomplete"),
        (http.client.BadStatusLine("secret"), "Malformed"),
        (
            HTTPError(
                "https://example.com?secret", 403, "secret", Message(), BytesIO()
            ),
            "HTTP 403",
        ),
    ],
)
def test_transport_errors_safe_and_not_retried(tmp_path, error, expected):
    calls = []

    def opener(*args, **kwargs):
        calls.append(kwargs["timeout"])
        raise error

    result = download_all([one()], tmp_path, opener=opener)[0]
    assert result.status == "failed" and expected in result.diagnostic
    assert "secret" not in result.diagnostic and calls == [10]
    assert list(tmp_path.iterdir()) == []


def test_redirect_refusal_and_real_loopback_server(tmp_path, fixture_server):
    routes = {
        "/file": (200, b"fixture", [("Content-Length", "7")]),
        "/redirect": (302, b"", [("Location", "/file")]),
        "/short": (200, b"short", [("Content-Length", "9")]),
    }
    with fixture_server(routes) as (base, calls):
        entries = [
            Download(base + path, name)
            for path, name in [
                ("/file", "good.txt"),
                ("/redirect", "redirect.txt"),
                ("/short", "short.txt"),
            ]
        ]
        results = download_all(entries, tmp_path, allow_loopback_http=True)
    assert [r.status for r in results] == ["success", "failed", "failed"]
    assert calls.count("/file") == 1
    assert "Redirect refused" in results[1].diagnostic
    assert (tmp_path / "good.txt").read_bytes() == b"fixture"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["good.txt"]
    assert (
        NoRedirects().redirect_request(None, None, 302, "", {}, "https://other") is None
    )


@pytest.mark.parametrize("kind", ["missing", "file", "symlink", "parent"])
def test_unsafe_output_directory(tmp_path, kind):
    path = tmp_path / "output"
    if kind == "file":
        path.write_text("keep")
    elif kind == "symlink":
        path.symlink_to(tmp_path, target_is_directory=True)
    elif kind == "parent":
        path = tmp_path / ".."
    with pytest.raises(DownloadError, match="Output directory"):
        download_all([one()], path)


def test_replaced_temporary_entry_is_not_published_or_deleted(tmp_path, monkeypatch):
    import os

    real_fsync = os.fsync

    def replace_temp(fd):
        real_fsync(fd)
        temporary = next(tmp_path.glob(".download-*.part"))
        temporary.unlink()
        temporary.write_bytes(b"unrelated replacement")

    monkeypatch.setattr("file_downloader.downloader.os.fsync", replace_temp)
    result = run(tmp_path, Response())
    assert result.status == "failed"
    assert "ownership changed" in result.diagnostic
    assert not (tmp_path / "sample.txt").exists()
    leftovers = list(tmp_path.glob(".download-*.part"))
    assert len(leftovers) == 1
    assert leftovers[0].read_bytes() == b"unrelated replacement"


def test_cleanup_failure_is_reported_without_reversing_published_success(
    tmp_path, monkeypatch
):
    real_unlink = Path.unlink

    def fail_owned_cleanup(path, *args, **kwargs):
        if path.name.startswith(".download-"):
            raise PermissionError("synthetic cleanup failure")
        return real_unlink(path, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", fail_owned_cleanup)
    result = run(tmp_path, Response(b"complete"))
    assert result.status == "success"
    assert "Could not remove" in result.diagnostic
    assert (tmp_path / "sample.txt").read_bytes() == b"complete"


def test_midstream_network_failure_counts_received_bytes_and_cleans(tmp_path):
    class Interrupted(Response):
        def read(self, size):
            if self.tell():
                raise TimeoutError("synthetic timeout")
            return super().read(3)

    response = Interrupted(b"abcdef")
    result = run(tmp_path, response)
    assert result.status == "failed" and result.bytes_received == 3
    assert response.closed and list(tmp_path.iterdir()) == []
