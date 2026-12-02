"""Capture actual installed CLI output against synthetic loopback fixtures only."""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def demo(workspace: Path) -> str:
    workspace = workspace.resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    run_dir = Path(tempfile.mkdtemp(prefix="synthetic-", dir=workspace))
    bodies = {
        "/alpha": b"alpha payload\n",
        "/beta": b"beta payload\n",
        "/bad": b"not matching\n",
    }

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = bodies[self.path]
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    entries = [
        {
            "url": base + path,
            "filename": path[1:] + ".txt",
            "sha256": hashlib.sha256(body).hexdigest() if path != "/bad" else "0" * 64,
        }
        for path, body in bodies.items()
    ]
    manifest = run_dir / "manifest.json"
    manifest.write_text(json.dumps({"downloads": entries}))
    console = Path(sys.executable).parent / "file-downloader"
    transcript = [
        "PROJECT 008 — ACTUAL INSTALLED CLI / SYNTHETIC LOOPBACK DEMONSTRATION",
        "All payloads are synthetic; no external or private files were downloaded.",
        "A deliberate checksum failure demonstrates independent success and cleanup.",
        "Commands below use sanitized placeholders for local paths.",
        "",
    ]
    try:
        for label, command, mode in [
            ("file-downloader", [sys.executable, "-I", str(console)], "text"),
            (
                "python -I -m file_downloader",
                [sys.executable, "-I", "-m", "file_downloader"],
                "json",
            ),
        ]:
            output = run_dir / mode
            output.mkdir()
            result = subprocess.run(
                [
                    *command,
                    "download",
                    str(manifest),
                    "--output-dir",
                    str(output),
                    "--workers",
                    "3",
                    "--allow-loopback-http",
                    "--format",
                    mode,
                ],
                capture_output=True,
                text=True,
            )
            assert result.returncode == 1 and not result.stderr
            assert sorted(p.name for p in output.iterdir()) == ["alpha.txt", "beta.txt"]
            for name in ["alpha", "beta"]:
                assert (output / f"{name}.txt").read_bytes() == bodies[f"/{name}"]
            if mode == "json":
                report = json.loads(result.stdout)
                assert report["summary"]["success"] == 2
                assert report["summary"]["failed"] == 1
            transcript += [
                f"$ {label} download <manifest> --output-dir <new-directory> "
                f"--workers 3 --allow-loopback-http --format {mode}",
                result.stdout.rstrip(),
                "exit status: 1 (intentional mixed result)",
                "",
            ]
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
    transcript.append(
        "Verified: both entry points; two complete files; failed file absent; "
        "no owned temporary files remain."
    )
    return "\n".join(transcript) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    transcript = demo(args.workspace)
    if args.output:
        args.output.write_text(transcript)
    print(transcript, end="")
