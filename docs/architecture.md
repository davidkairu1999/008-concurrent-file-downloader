# Architecture and safety decisions

## Data flow

`cli.py → models.py → downloader.py → reporting.py`

The CLI parses intent and output mode. Models enforce the bounded manifest
contract. `safety.py` inspects paths and manifest files without following links.
The downloader coordinates workers and owns streaming/publication. Reporting
uses immutable results and excludes URLs. Runtime code uses only Python's standard
library; the network opener and monotonic clock are injectable test boundaries.

## Concurrency and ordering

`ThreadPoolExecutor` schedules at most the requested 1–8 workers. While one worker
waits on network or disk I/O, another can make progress. This is an I/O concurrency
example, not a claim that Python threads accelerate CPU-heavy calculations.
The manifest bounds queued work at twenty items. Every worker has its own response,
hash accumulator, temporary file and result. No shared byte counter is needed in
the MVP. `executor.map` returns results in input order, independent of completion
order; a slow first item can delay reporting while later items still finish.

A worker translates expected transport/filesystem failures into an individual
failed result. Other independent items continue. Whole-operation validation runs
before the executor: invalid URLs, duplicate names, limits or output directories
must not partially start a malformed request.

## Streaming and verification

Each worker performs one GET with normal HTTPS verification, identity encoding,
a finite socket timeout, no proxy inheritance and no redirects or retry loop.
A fresh urllib opener avoids sharing mutable handler state between threads.
HTTP 200 denotes a requested complete file; partial responses are not resumed.

The body is consumed in chunks of at most 64 KiB. Near the per-file cap, one extra
byte is allowed to be read only to detect overflow; that oversized chunk is never
written. `hashlib.sha256.update` accumulates a digest without retaining the full
body in memory. A single valid Content-Length is checked both before downloading
and against actual received bytes. Missing length is supported; size limits still
apply. Conflicting Content-Length/Transfer-Encoding framing is refused.

After the final byte, the expected SHA-256, if present, must match. A checksum is
only as trustworthy as its source; it does not authenticate an unknown publisher.
Failures preserve existing destinations and remove only owned temporary files.
Elapsed time uses a monotonic clock and includes per-worker safety checks, transfer,
verification, publication and cleanup, but excludes time waiting in the queue.
Socket timeout is not a whole-operation deadline.

## No-clobber publication

The explicit output directory must already exist. Every component is checked for
symlinks and must be a real directory. Conservative filenames have no directory
separators; they are unique ignoring case. Existing names are checked before
networking, before temporary creation and before publication. A case-insensitive
collision fails the affected item even on a case-sensitive filesystem.

`tempfile.mkstemp` creates an exclusive private file in the output directory. The
worker records device/inode identity, streams bytes, flushes and fsyncs the file,
and verifies the temporary entry still has that identity and one hard link.
`os.link(temporary, destination)` publishes the completed inode exclusively. If
the destination appeared after the prior check, linking fails instead of replacing
it. Filesystems without hard links produce an individual failure; no overwriting
rename fallback exists. The temporary name is then unlinked, leaving one published
link with restrictive permissions.

Cleanup compares recorded identity before unlinking. A replaced entry is preserved
and reported. Cleanup errors are visible; publication is not reversed after a
complete file has become visible. This is single-operator tooling, not a concurrent
filesystem transaction: a hostile process can still mutate parent directories
between path checks, and casefold checks are not cross-process locks. The code does
not inspect or delete unrelated temporary files.

## Privacy and error handling

Manifest contents may include sensitive URL query parameters. Neither text nor
JSON results include URLs. Known errors use fixed messages and HTTP status codes;
raw exception messages are not exposed. Argument parser failures also avoid
reflecting input arguments. Network credentials embedded in URLs are rejected.
The only HTTP exception is an explicit fixture flag for literal loopback IPs;
`localhost` and public HTTP remain refused. Downloaded files are never executed.

## Testing boundaries

Synthetic response streams cover error paths that real services cannot provide
reliably. Local fixture servers exercise urllib, redirects and incomplete bodies.
The concurrency test uses a barrier and events: three workers must enter before
the controller releases them, establishing overlap without a timing-speed claim.
A separate event makes the second item finish first and verifies stable reporting
order. Publication tests simulate destination races, unavailable hard-link support,
temporary-file replacement and cleanup failure.

The clean-wheel check installs into a fresh virtual environment, uses `python -I`,
verifies imports come from site-packages, and runs both actual entry points with a
working directory outside the checkout. All its generated files remain under
`.qa` inside this project. CI and demonstrations make no live external downloads.
