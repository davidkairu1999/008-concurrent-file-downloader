# Verification evidence

Local verification was performed with Python 3.12.2, pytest 9.2.0 and pinned
development tools. No live external download was used for application testing.

| Check | Actual result |
|---|---|
| `ruff check .` | PASS |
| `ruff format --check .` | PASS |
| `pytest --cov=file_downloader --cov-branch ...` | 113 passed |
| Statement coverage | 309 / 315 statements: 98.10% |
| Branch coverage | 104 / 108 branches: 96.30% |
| Combined coverage.py measure | 97.64% |
| `python -m pip check` | No broken requirements |
| `pip-audit --disable-pip --no-deps -r requirements-dev.txt` | No known vulnerabilities found |
| Source distribution and wheel | PASS: sdist and wheel built with `python -m build --no-isolation` |
| Clean installed wheel | PASS: fresh venv, no runtime dependencies, `-I`, external cwd, both entry points and synthetic demo |

Coverage measurements come from `coverage.json`, not the rounded terminal table.
The module entry point is executed in subprocess checks, which this in-process
coverage run does not instrument. Uncovered statements also include defensive
filesystem-change branches and an unexpected successful status response. No
arbitrary test count or coverage threshold is claimed.

The test suite uses injected synthetic response streams and actual synthetic
loopback HTTP servers. A barrier/event test establishes three overlapping workers
and the configured upper bound without requiring a speed benchmark. A separate
event-controlled test verifies manifest ordering when workers finish out of order.
No performance speedup has been benchmarked.

Safety checks include duplicate/case-colliding filenames, existing destinations,
symlink paths, invalid manifests, byte-limit boundaries with/without length headers,
short bodies, checksum mismatches, redirects, TLS errors, timeouts, partial reads,
no-clobber publication races, unavailable hard-link support, temporary identity
replacement, cleanup errors and independent success after a worker failure.

`docs/demo.txt` is captured from actual installed console and module entry points.
It contains synthetic loopback payloads only. Each demonstration publishes
`alpha.txt` (14 bytes) and `beta.txt` (13 bytes), rejects a deliberately incorrect
checksum for `bad.txt` after 13 received bytes, reports 2 successes / 1 failure /
40 received bytes, and returns exit code 1. Both output directories were verified:
the failed destination and owned temporary files were absent. Latencies are actual
observations for these small local fixtures, not general performance claims.

The CI workflow repeats lint, formatting, synthetic tests/coverage, dependency
checks, builds and a clean-wheel demonstration. GitHub publication, exact release
SHA and matching CI are verified separately by the release process; they must not
be inferred from local success.

Packaging was executed successfully. The clean-wheel run imported the package from
its fresh environment's site-packages, passed `pip check`, and exercised both entry
points with `python -I`. Its working directory was the authorized workspace parent,
outside this source checkout; generated files stayed under this project's `.qa`.
The installed-wheel synthetic demonstration independently verified the same mixed
result and complete-file/cleanup guarantees. Detailed local build and installation
logs are ignored under `.qa` and CI uploads equivalent packaging/demo artifacts.
