"""Bounded I/O concurrency and exclusive publication of complete downloads."""

import hashlib
import http.client
import math
import os
import ssl
import stat
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .models import (
    DEFAULT_MAX_BYTES,
    MAX_FILE_BYTES,
    Download,
    DownloadError,
    Result,
    validate_entries,
)
from .safety import checked_directory, require_absent

CHUNK_BYTES = 64 * 1024


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def open_response(request, *, timeout):
    # A fresh opener per worker avoids shared mutable handler state. Loopback
    # fixtures and explicit remote URLs bypass ambient proxy configuration.
    return build_opener(ProxyHandler({}), NoRedirects()).open(request, timeout=timeout)


def _declared_length(headers, maximum: int) -> int | None:
    values = headers.get_all("Content-Length", [])
    transfer = headers.get_all("Transfer-Encoding", [])
    if transfer and (values or transfer != ["chunked"]):
        raise DownloadError("Unsupported or conflicting HTTP body framing headers.")
    if not values:
        return None
    if len(values) != 1 or not values[0].isascii() or not values[0].isdigit():
        raise DownloadError("Invalid or duplicate Content-Length header.")
    if len(values[0]) > 12:
        raise DownloadError("Declared response length exceeds the per-file limit.")
    length = int(values[0])
    if length > maximum:
        raise DownloadError("Declared response length exceeds the per-file limit.")
    return length


def _diagnostic(error: Exception) -> str:
    if isinstance(error, DownloadError):
        return str(error)
    if isinstance(error, HTTPError):
        status = error.code
        error.close()
        if 300 <= status < 400:
            return "Redirect refused; provide the final authorized HTTPS URL."
        return f"HTTP {status}; no retry attempted."
    reason = error.reason if isinstance(error, URLError) else error
    if isinstance(reason, ssl.SSLError):
        return "TLS verification or connection failed."
    if isinstance(reason, TimeoutError):
        return "Socket timeout; no retry attempted."
    if isinstance(reason, http.client.IncompleteRead):
        return "Incomplete response body."
    if isinstance(reason, http.client.HTTPException):
        return "Malformed HTTP response."
    if isinstance(reason, FileExistsError):
        return "Destination exists or collides by case; no file was overwritten."
    if isinstance(reason, ValueError):
        return "Output directory became unsafe; no overwrite attempted."
    if isinstance(reason, OSError):
        return "Network or filesystem operation failed; no overwrite attempted."
    return "Network request failed; no retry attempted."


def _download_one(item, directory, maximum, timeout, opener, clock):
    started = clock()
    received = 0
    digest = hashlib.sha256()
    temporary = None
    temporary_identity = None
    status, checksum, diagnostic = "failed", None, None
    try:
        require_absent(directory, item.filename)
        request = Request(
            item.url,
            headers={
                "User-Agent": "project100-file-downloader/1.0",
                "Accept-Encoding": "identity",
            },
        )
        with opener(request, timeout=timeout) as response:
            if response.status != 200:
                raise DownloadError("Expected HTTP 200 for a complete file response.")
            encoding = response.headers.get("Content-Encoding", "identity").lower()
            if encoding != "identity":
                raise DownloadError(
                    "Unexpected Content-Encoding; only identity is accepted."
                )
            declared = _declared_length(response.headers, maximum)
            require_absent(directory, item.filename)
            fd, name = tempfile.mkstemp(
                prefix=".download-", suffix=".part", dir=directory
            )
            temporary = Path(name)
            info = os.fstat(fd)
            temporary_identity = (info.st_dev, info.st_ino)
            with os.fdopen(fd, "wb") as stream:
                while True:
                    # Read at most one byte beyond the limit to detect overflow.
                    chunk = response.read(min(CHUNK_BYTES, maximum - received + 1))
                    if not chunk:
                        break
                    received += len(chunk)
                    if received > maximum:
                        raise DownloadError(
                            "Response exceeded the per-file byte limit."
                        )
                    digest.update(chunk)
                    stream.write(chunk)
                if declared is not None and received != declared:
                    raise DownloadError(
                        "Received byte count does not match Content-Length."
                    )
                actual = digest.hexdigest()
                if item.sha256 is not None and actual != item.sha256:
                    raise DownloadError(
                        "SHA-256 checksum mismatch; file was not published."
                    )
                stream.flush()
                os.fsync(stream.fileno())
        require_absent(directory, item.filename)
        info = temporary.lstat()
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or (info.st_dev, info.st_ino) != temporary_identity
        ):
            raise DownloadError(
                "Temporary file ownership changed; publication refused."
            )
        # link() fails if the destination exists. There is no overwriting fallback.
        os.link(temporary, directory / item.filename, follow_symlinks=False)
        status, checksum = "success", actual
    except (
        DownloadError,
        OSError,
        ValueError,
        URLError,
        http.client.HTTPException,
    ) as error:
        diagnostic = _diagnostic(error)
    finally:
        if temporary is not None:
            try:
                info = temporary.lstat()
                if (info.st_dev, info.st_ino) != temporary_identity:
                    raise OSError("Temporary entry no longer belongs to this operation")
                temporary.unlink()
            except OSError:
                # Preserve published success while reporting cleanup failure.
                note = "Could not remove this operation's temporary file."
                diagnostic = f"{diagnostic} {note}" if diagnostic else note
    elapsed = max(0.0, clock() - started)
    return Result(item.filename, status, received, checksum, elapsed, diagnostic)


def download_all(
    entries: list[Download],
    output_dir: Path,
    *,
    workers: int = 3,
    max_bytes: int = DEFAULT_MAX_BYTES,
    timeout: float = 10,
    allow_loopback_http: bool = False,
    opener=open_response,
    clock=time.monotonic,
) -> list[Result]:
    if type(workers) is not int or not 1 <= workers <= 8:
        raise DownloadError("Workers must be an integer from 1 to 8.")
    if type(max_bytes) is not int or not 1 <= max_bytes <= MAX_FILE_BYTES:
        raise DownloadError("Per-file max bytes must be 1–104857600 (100 MiB).")
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not math.isfinite(timeout)
        or not 0.1 <= timeout <= 60
    ):
        raise DownloadError(
            "Socket timeout must be finite and between 0.1 and 60 seconds."
        )
    # Validate programmatic callers before workers or networking.
    checked = validate_entries(
        {
            "downloads": [
                {"url": e.url, "filename": e.filename, "sha256": e.sha256}
                for e in entries
            ]
        },
        allow_loopback_http=allow_loopback_http,
    )
    try:
        directory = checked_directory(output_dir)
    except (OSError, ValueError) as error:
        raise DownloadError(
            "Output directory must already exist without symlink components."
        ) from error
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="download") as pool:
        # executor.map yields in input order despite out-of-order worker completion.
        return list(
            pool.map(
                lambda item: _download_one(
                    item, directory, max_bytes, timeout, opener, clock
                ),
                checked,
            )
        )
