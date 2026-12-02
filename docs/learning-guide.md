# Learning guide — Project 008

Implementation evidence is available, but personal documentation review, a code
walkthrough and an independently written change remain pending. Do not mark this
project Completed until those activities are actually verified.

## Source-reading order

1. `models.py`: bounded inputs, immutable download/result records and URL/name rules.
2. `safety.py`: lexical path checks, regular-file reads and case-insensitive collisions.
3. `downloader.py`: trace one worker from absent destination to exclusive publication.
4. `download_all`: identify what happens before the executor and what each thread owns.
5. `reporting.py` and `cli.py`: follow one successful and one failed result to exit status.
6. `tests/test_downloader.py`: read the synchronization and no-clobber tests closely.

## New concepts

**I/O-bound concurrency.** A thread waiting for a socket need not stop another
thread from downloading. A pool limits active workers; it does not imply all jobs
finish simultaneously or that CPU work becomes faster.

**Streaming.** Process a small chunk, update its hash, write it and discard it.
Memory usage depends primarily on chunk size and worker count rather than total
payload size. A server's length claim is checked but never trusted as the only cap.

**Shared state.** Each worker owns its counters and hash. Shared mutable state would
need coordination. The reserved batch budget is an example where a lock becomes
necessary, because several workers could otherwise spend the same remaining budget.

**Publication.** A filename should become visible only after the bytes are complete
and verified. Hard-link creation provides exclusive no-overwrite publication, unlike
an overwriting rename. Atomic publication does not mean the entire filesystem is
transactional or that a hostile concurrent writer is harmless.

**Determinism.** Results follow manifest order, while durations and thread completion
order vary. Do not confuse stable report ordering with identical timing measurements.

## Prediction exercises

* With six entries and three workers, which objects are shared and which are private?
  Predict what changes if the first network response is slow.
* A response omits Content-Length and sends one byte more than the configured cap.
  Predict received-byte reporting, temporary cleanup and destination visibility.
* The expected digest is correct but another process creates the destination just
  before `os.link`. Predict the result and explain which data is preserved.
* `REPORT.txt` already exists while the manifest requests `report.txt`. Explain why
  this is rejected even on a case-sensitive filesystem.
* Two entries succeed and one fails. Predict stdout shape and exit code in JSON mode.

## Debugging exercises

Use copies of synthetic test fixtures under `.qa`; never experiment on personal files.

* Change a fake Content-Length to exceed the fixture body and find the validation point.
* Inject a timeout after the first chunk. Check byte count, closed response and cleanup.
* Temporarily reverse the input order in the event-controlled completion test. Explain
  why reporting still follows input order rather than the fastest worker.
* Inject an `os.link` failure and show that no overwriting fallback occurs.
* Remove the fixture HTTP flag and explain why the server receives zero requests.

## Interview questions

* Why use threads here instead of processes? What workload would change the answer?
* What is the difference between a socket timeout and a total deadline?
* Why verify both expected SHA-256 and Content-Length? What does neither guarantee?
* Why is an existence check followed by an overwriting move unsafe?
* How can a test prove concurrent execution without asserting a speedup?
* Why does a worker failure become a result rather than aborting every item?
* What races remain under the documented single-operator assumption?

## Reserved independent challenge — `--total-max-bytes`

Do not implement this feature until performing the independent practice.

Acceptance criteria:

* Add an optional positive bounded batch byte budget.
* Coordinate shared accounting with a lock or another clearly explained primitive.
* Define whether accounting charges received bytes or published bytes, and how failed
  downloads count. Make the documented semantics match every result.
* Prevent concurrent workers from overspending the budget through a check/update race.
* Preserve existing per-file caps, checksums, no-clobber publication, cleanup, result
  ordering and zero-overwrite guarantees.
* Add focused synthetic tests using events/barriers for simultaneous budget pressure.
* Retain existing behavior when the flag is absent. Update help and documentation.

Record the change and explain it in your own words before requesting learning
completion verification. Passing the supplied tests alone is not evidence of that
personal walkthrough.
