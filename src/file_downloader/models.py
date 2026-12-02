"""Validated manifest inputs and deterministic result records."""

import ipaddress
import json
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from .safety import read_regular

MAX_MANIFEST_BYTES = 64 * 1024
MAX_ENTRIES = 20
DEFAULT_MAX_BYTES = 20 * 1024 * 1024
MAX_FILE_BYTES = 100 * 1024 * 1024
RESERVED_NAMES = {"CON", "PRN", "AUX", "NUL"} | {
    f"{prefix}{number}" for prefix in ("COM", "LPT") for number in range(1, 10)
}


class DownloadError(Exception):
    """A deliberately safe diagnostic that does not include a supplied URL."""


@dataclass(frozen=True)
class Download:
    url: str
    filename: str
    sha256: str | None = None


@dataclass(frozen=True)
class Result:
    filename: str
    status: str
    bytes_received: int
    sha256: str | None
    elapsed_seconds: float
    diagnostic: str | None = None


def validate_filename(value: object) -> str:
    if (
        not isinstance(value, str)
        or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,119}", value) is None
        or value.endswith(".")
        or value.split(".")[0].upper() in RESERVED_NAMES
    ):
        raise DownloadError(
            "Filename must be 1–120 ASCII letters/digits/dots/dashes/underscores, "
            "start with a letter or digit, and avoid reserved names or a final dot."
        )
    return value


def validate_url(value: object, *, allow_loopback_http: bool = False) -> str:
    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= 2048
        or not value.isascii()
        or any(c.isspace() or not c.isprintable() for c in value)
        or "\\" in value
    ):
        raise DownloadError(
            "URL must be 1–2048 printable ASCII characters without spaces."
        )
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise DownloadError("URL has an invalid host or port.") from exc
    if parsed.username is not None or parsed.password is not None or parsed.fragment:
        raise DownloadError("URL credentials and fragments are not permitted.")
    if not hostname or port == 0:
        raise DownloadError("URL requires a valid host and port.")
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        address = None
        if len(hostname) > 253 or any(
            re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
            is None
            for label in hostname.split(".")
        ):
            raise DownloadError(
                "URL host must be a valid ASCII hostname or IP literal."
            ) from None
    if parsed.scheme == "https":
        return value
    if (
        parsed.scheme == "http"
        and allow_loopback_http
        and address is not None
        and address.is_loopback
    ):
        return value
    raise DownloadError(
        "HTTPS is required; the fixture flag permits only literal loopback HTTP."
    )


def validate_entries(
    data: object, *, allow_loopback_http: bool = False
) -> list[Download]:
    if not isinstance(data, dict) or set(data) != {"downloads"}:
        raise DownloadError("Manifest must be an object with only a 'downloads' list.")
    entries = data["downloads"]
    if not isinstance(entries, list) or not 1 <= len(entries) <= MAX_ENTRIES:
        raise DownloadError("Manifest must contain 1–20 downloads.")
    result = []
    seen = set()
    for entry in entries:
        if (
            not isinstance(entry, dict)
            or not {"url", "filename"} <= set(entry)
            or not set(entry) <= {"url", "filename", "sha256"}
        ):
            raise DownloadError(
                "Each download requires url, filename and optional sha256."
            )
        filename = validate_filename(entry["filename"])
        if filename.casefold() in seen:
            raise DownloadError("Duplicate or case-insensitively colliding filenames.")
        seen.add(filename.casefold())
        checksum = entry.get("sha256")
        if checksum is not None and (
            not isinstance(checksum, str)
            or re.fullmatch(r"[0-9a-fA-F]{64}", checksum) is None
        ):
            raise DownloadError(
                "Expected SHA-256 must contain exactly 64 hexadecimal digits."
            )
        result.append(
            Download(
                validate_url(entry["url"], allow_loopback_http=allow_loopback_http),
                filename,
                checksum.lower() if checksum is not None else None,
            )
        )
    return result


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate manifest key")
        result[key] = value
    return result


def _constant(value):
    raise ValueError("Nonfinite manifest number")


def load_manifest(path: Path, *, allow_loopback_http: bool = False) -> list[Download]:
    try:
        raw = read_regular(path, MAX_MANIFEST_BYTES)
        data = json.loads(
            raw.decode("utf-8"), object_pairs_hook=_object, parse_constant=_constant
        )
    except (OSError, ValueError, UnicodeError, RecursionError) as exc:
        raise DownloadError(
            "Cannot read a valid, regular manifest of at most 64 KiB."
        ) from exc
    return validate_entries(data, allow_loopback_http=allow_loopback_http)
