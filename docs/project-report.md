# Project 008/100 — Concurrent File Downloader

**Result: PASS. Curriculum status: Implemented. Personal learning: pending.**

This report records verified application publication and the consolidated 006–010 portfolio/index integration. It does not claim personal mastery or completion. Verification timestamps are recorded in UTC; the live check occurred at 2026-12-02T05:23:42.445Z.

## Repository and verified release

- Public repository: [008-concurrent-file-downloader](https://github.com/davidkairu1999/008-concurrent-file-downloader). Owner: `davidkairu1999`; default branch: `main`.
- Application release SHA: `7bfc00a5e0c055f6438d6bb2a69af3c2c61566b8`.
- Matching successful application CI: [run 46814851010](https://github.com/davidkairu1999/008-concurrent-file-downloader/actions/runs/46814851010).
- Published file hashes matched the local release tree; the release working tree was clean and synchronized.

This report is an evidence-only follow-up to that verified application release. The consolidated batch handoff records the final report commit and its own matching CI after publication; the application evidence above remains tied to its exact tested revision.

## Implemented features

`file-downloader` and `python -m file_downloader` process bounded 1–20-item manifests with ThreadPoolExecutor, three default/eight maximum workers, streamed hashes, optional expected SHA-256, bounded per-file bytes, elapsed time and ordered text/JSON outcomes. Independent successes are preserved when another download fails.

## Architecture and safety decisions

A bounded manifest parser validates 1–20 HTTPS URLs, conservative unique filenames and optional SHA-256 expectations. A ThreadPoolExecutor streams each response to a private owned temporary file, enforces headers/size/checksum contracts and publishes completed data with exclusive hard links. Results retain input order across concurrent completion.

- Default to three workers with an eight-worker cap; enforce 20 MiB per file by default and a bounded configurable maximum of 100 MiB.
- Use HTTPS with certificate verification, no redirects/retries and a literal-loopback-only HTTP fixture option for tests.
- Publish with filesystem-supported exclusive hard links and no overwriting fallback; document concurrent filesystem and socket-timeout limits.

## Observed verification

| Check | Actual result |
|---|---|
| Python / packaging | Python 3.12; src package; console and module entry points |
| Automated tests | 113 passed |
| Statement coverage | 309/315 = 98.10% |
| Branch coverage | 104/108 = 96.30% |
| Combined coverage | 97.64% |
| Ruff lint and formatting | Passed |
| Dependency consistency | Passed |
| Pinned dependency vulnerability audit | Zero known findings at execution time |
| Source distribution and wheel builds | Passed |
| Clean installed wheel outside source checkout | Passed, including both entry points |
| Synthetic end-to-end demonstration | Passed; intentional negative outcomes were checked |

Actual overlapping worker execution and concurrency limits are tested with synchronization events rather than timing-only assertions. The deliberately failed demo checksum correctly returns exit 1 while preserving the two successful files.

Actual synthetic installed-wheel downloader transcript: two successful checksum-verified files and one deliberate checksum failure, 40 bytes received, exit 1 and preserved successful outputs. No external or private data was downloaded.

The [actual terminal transcript](demo.txt) and [rendered demonstration](demo.png) use only synthetic fixtures. No personal credentials, private downloads or unknown external test suites were used. The dependency audit is a time-specific advisory check, not a guarantee of future vulnerability absence.

## Shared publication evidence

- Portfolio commit: `195cc2d3bdaebe972f72e868933df8a25dd3e2d9`.
- Matching successful validation/deployment: [run 46816537109](https://github.com/davidkairu1999/davidkairu1999.github.io/actions/runs/46816537109).
- Local portfolio checks: npm ci, lint, TypeScript, 73 unit/component tests, production build and 20 browser/accessibility tests passed.
- [Live portfolio](https://davidkairu1999.github.io/#project100): this record rendered Implemented with its verified source link and matching demonstration-image hash. All five new records passed; no browser errors or external browser requests were observed.
- Master index commit: `e8eb56ba9d22a6866e10edc38d0f10492d5e7558`. [Published index](https://github.com/davidkairu1999/project100-index): remote README bytes matched the local file.
- Curriculum totals: **10 Implemented / 100; 0 Completed / 100**. Project 000 is excluded.
- All original IDs, titles, levels and ordering were preserved, along with prior progress records and learning flags. Projects 001–005, the home/profile repositories, global Git/authentication configuration and unrelated projects were not modified by this batch.

## Learning artifacts and independent practice

Read [architecture.md](architecture.md), [learning-guide.md](learning-guide.md), [verification.md](verification.md) and [demo.txt](demo.txt). The learning guide includes source-reading order, explanations, prediction/debugging exercises and interview questions.

Reserved independent change: **`--total-max-bytes`: enforce a synchronized total byte budget while preserving per-file bounds.** This feature is deliberately not implemented.

Documentation review, personal code walkthrough and independently implemented change remain **pending**. All corresponding portfolio completion flags remain false.

## Draft résumé evidence

Built a concurrent Python downloader with streamed SHA-256 verification, bounded worker pools and exclusive no-overwrite publication; verified 113 synthetic tests, including synchronized overlap and partial-failure cleanup.

Review this draft against personal understanding before using it. It describes implemented evidence, not independent mastery or production service experience.

## Limitations and blockers

Requires filesystem hard-link support; there is no overwriting fallback. Socket timeouts are not total deadlines. Single-operator filesystem assumptions apply. No crawling, retries, resume support or aggregate byte budget yet.

No implementation, publication or shared-integration blocker remains. Personal learning and the reserved challenge remain pending. Project 011 was not started.
