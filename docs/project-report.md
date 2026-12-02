# Project 008/100 — Concurrent File Downloader

## Status and scope

Local application verification: PASS. GitHub publication, matching remote CI and
shared portfolio/index integration are separate release steps and remain pending
until their verified evidence is added. This project must not be marked Completed:
personal documentation review, walkthrough and independent practice remain pending.

Intended authorized repository:
https://github.com/davidkairu1999/008-concurrent-file-downloader

## Implemented behavior

* Installable `file-downloader` console command and `python -m file_downloader`.
* Strict JSON manifest: 1–20 explicit authorized URLs, conservative filenames and
  optional trusted SHA-256 digests, within 64 KiB.
* ThreadPoolExecutor with 3 default workers and an enforced maximum of 8.
* Incremental streams, SHA-256 calculation, Content-Length validation and configurable
  per-file caps: 20 MiB default, 100 MiB maximum.
* HTTPS with normal certificate verification, no redirects, no retries, and an
  explicit literal-loopback HTTP fixture option.
* Exclusive private temporary files, verified complete content, atomic no-clobber
  hard-link publication, owned-file cleanup and independent mixed results.
* Deterministic manifest-order text/JSON reports, received-byte counts, elapsed time,
  safe diagnostics and success/mixed/usage exit statuses.

## Architecture and decisions

Input validation, path safety, concurrent transfer, reporting and CLI concerns are
separated. Injected opener and monotonic-clock boundaries make error behavior
testable. Fresh per-worker openers avoid shared mutable handler state. Hard-link
publication prevents overwrites even when a destination appears after inspection.
Raw URLs and exception text are omitted from reports to avoid leaking query values.
Explicit upper bounds keep the educational MVP finite without adding a complex
HTTP framework or runtime dependencies.

Genuine engineering challenges included proving concurrency without fragile timing,
maintaining report order despite reverse completion, enforcing limits without
Content-Length, protecting late publication races and refusing cleanup of a replaced
temporary entry.

## Measured verification

113 tests passed. Statement coverage is 309/315 (98.10%); branch coverage is 104/108
(96.30%); coverage.py combined coverage is 97.64%. Ruff lint and formatting pass.
Dependency consistency passes and the pinned dependency audit found no known
vulnerabilities. Source distribution and wheel builds passed. A fresh installed-wheel environment
passed dependency checks and both entry points under isolated Python, with cwd
outside the checkout and synthetic fixture writes contained under `.qa`. Evidence
is recorded in `docs/verification.md` and ignored `.qa/evidence.json`.

The actual sanitized `docs/demo.txt` captures both installed entry points using
synthetic local fixtures: two complete files published, one deliberate checksum
failure, deterministic results and exit status 1. No external download or private
user content was used. No general speedup benchmark or live-provider claim is made.

## Learning resources and reserved challenge

Architecture: `docs/architecture.md`.
Learning guide: `docs/learning-guide.md`.
Independent challenge: add `--total-max-bytes` with synchronized accounting across
workers, focused event/barrier tests and preserved per-file/no-overwrite guarantees.
This feature is deliberately not implemented.

## Draft résumé evidence

Built a Python concurrent file downloader with bounded streaming, SHA-256 and
length verification, exclusive no-overwrite publication and deterministic mixed
results; verified safety and actual worker overlap with 113 synthetic tests and
98.10% statement / 96.30% branch coverage.

This is implementation evidence, not a claim that the user's personal learning
review or independently implemented extension has been completed.

## Limitations

Single-operator local filesystem assumptions; no defense against hostile concurrent
parent-path mutation. No total deadline, global byte budget, authentication, resume,
proxy support, content execution, retries or crawling. Hard-link support is required.
The audit reports currently known dependency vulnerabilities, not an independent
security assessment. Source publication and shared integration require separate
verified release evidence.

## Release evidence placeholders

* Published final commit: pending verification.
* Matching successful CI URL: pending verification.
* Portfolio commit/deployment and live entry: pending verification.
* Master index synchronization: pending verification.
