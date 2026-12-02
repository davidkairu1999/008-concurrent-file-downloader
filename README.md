# Project 008 — Concurrent File Downloader

An installable Python 3.12 CLI for a small manifest of explicitly authorized files.
It streams downloads concurrently, verifies their lengths and optional SHA-256
checksums, and publishes complete files without overwriting existing data.

This educational project demonstrates I/O-bound multithreading and safe failure
handling. Personal learning review and the independent challenge remain pending.

## Install

Use Python 3.12 and a project-local virtual environment:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip install --no-build-isolation -e .
file-downloader --help
python -m file_downloader --version
```

Runtime dependencies: Python's standard library only. All development dependencies,
including transitive packages and packaging tools, are pinned in
`requirements-dev.txt`. Never install them into a global Python environment.

## Use

Create an explicitly authorized manifest:

```json
{
  "downloads": [
    {
      "url": "https://example.com/authorized-file.txt",
      "filename": "example.txt"
    }
  ]
}
```

The example URL demonstrates syntax; it is not a promise that the file exists.
Add `"sha256": "<64 hexadecimal digits>"` when a trusted expected digest is known.
Create the output directory yourself, then run:

```sh
mkdir -p .qa/downloads
file-downloader download manifest.json --output-dir .qa/downloads
file-downloader download manifest.json --output-dir .qa/downloads --workers 4
file-downloader download manifest.json --output-dir .qa/downloads --format json
file-downloader download manifest.json --output-dir .qa/downloads --max-bytes 1048576
python -m file_downloader download manifest.json --output-dir .qa/downloads
```

Use a new empty directory or new names for repeated runs: existing destinations
are never replaced. An existing destination fails that item while independent
items can succeed. An invalid manifest or unsafe output directory rejects the
whole operation before any network request.

## Bounded behavior

| Limit | Value |
|---|---|
| Manifest | 64 KiB UTF-8 JSON; exactly one `downloads` list |
| Entries | 1–20; each has `url`, `filename`, optional `sha256` |
| Workers | 3 by default; configurable from 1–8 |
| Per-file bytes | 20 MiB default; `--max-bytes` from 1 byte to 100 MiB |
| Socket timeout | 10 seconds default; `--timeout` from 0.1–60 seconds |
| Streaming read | At most 64 KiB, reduced near the byte limit |
| URL | Up to 2048 printable ASCII characters; HTTPS |
| Filename | 1–120 ASCII characters; letters, digits, `.`, `_`, `-` |

Names must begin with a letter or digit, avoid reserved device names and trailing
dots, and be unique ignoring case. Paths, hidden names, traversal and absolute
filenames are rejected. Unicode URL paths must be percent encoded and Unicode
hostnames supplied as ASCII IDNA names.

Each result includes filename, success/failure, bytes received, elapsed monotonic
time, SHA-256 for a successfully published file, and a safe diagnostic. Results
retain manifest ordering regardless of completion ordering. Timing values vary
between runs; deterministic reporting means stable order and structure.

Exit codes: `0` all items succeeded; `1` at least one item failed; `2` invalid
arguments, manifest or output directory. JSON success/mixed-result stdout is one
JSON document. Usage diagnostics go to stderr. Reports omit raw URLs and query
parameters; do not publish private manifests.

## Network and filesystem safety

* HTTPS uses normal certificate verification. No redirect following or retries.
* Only HTTP 200 complete responses and identity content encoding are accepted.
  Content-Length, when present, must be a single valid nonnegative integer and
  match the received body. Conflicting framing headers are rejected.
* Size enforcement happens incrementally even without Content-Length. The reported
  received count can be one byte above the limit when detecting an oversized body;
  the oversized file is never published.
* `--allow-loopback-http` is an explicit fixture-only option for literal loopback
  addresses such as `127.0.0.1` and `::1`. It does not enable public HTTP or hostname
  aliases such as `localhost`. Tests and demos use only synthetic loopback servers.
* URL credentials, fragments, controls and unsupported schemes are refused.
  Ambient proxy settings are deliberately bypassed. There is no authentication,
  crawling, network discovery, resume, decompression or background operation.
* Output must be an existing real directory with no symbolic-link components.
  Existing files, directories, symlinks and case-insensitive collisions fail safely.
* Each worker creates a private exclusive `.download-*.part` file in that directory,
  streams and verifies it, flushes it, then publishes through `os.link`. An existing
  destination makes publication fail atomically. There is no overwriting fallback
  if the filesystem lacks hard-link support.
* Cleanup targets only that operation's recorded temporary file identity.
  Unrelated `.part` files are left alone. If cleanup itself fails, the diagnostic
  says so; a complete file already published remains successful.

This assumes a single operator controls the directory. It is not a defense against
a hostile process mutating parent paths between checks, and case-insensitive name
checks are not a cross-process lock. Socket timeouts bound socket operations, not
a total wall-clock deadline. A slow server can keep making progress. Up to twenty
100 MiB files can consume roughly 2 GiB; there is no batch-wide byte budget yet.
SHA-256 detects differences from a trusted digest; it does not make an untrusted
file safe to execute. The downloader never executes downloaded content.

## Verify

```sh
mkdir -p .qa
ruff check .
ruff format --check .
pytest --cov=file_downloader --cov-branch --cov-report=term-missing --cov-report=json --cov-report=xml
python -m pip check
pip-audit --disable-pip --no-deps -r requirements-dev.txt
python -m build --no-isolation
python scripts/verify_wheel.py
python scripts/demo.py --workspace .qa/demo --output docs/demo.txt
```

Tests use mocked transports and synthetic local fixture servers; CI does not make
external downloads. A barrier/event test proves simultaneous worker execution
and the configured concurrency cap without elapsed-time assertions. The clean
wheel check uses a fresh environment, isolated Python, and a working directory
outside the source checkout.

See [verification evidence](docs/verification.md), the actual
[synthetic terminal demonstration](docs/demo.txt),
[architecture](docs/architecture.md), [learning guide](docs/learning-guide.md), and
[project report](docs/project-report.md).

The independent challenge is `--total-max-bytes`: add a synchronized batch byte
budget while preserving all per-file limits and safety guarantees. It is reserved
for the learner and is not implemented.
