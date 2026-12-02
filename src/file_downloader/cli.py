"""Command line boundary with explicit input/output locations and safe diagnostics."""

import argparse
import sys
from pathlib import Path

from . import __version__
from .downloader import download_all
from .models import DEFAULT_MAX_BYTES, DownloadError, load_manifest
from .reporting import render


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(2, "file-downloader: invalid arguments; see --help.\n")


def parser():
    app = SafeParser(
        prog="file-downloader",
        description="Download explicitly authorized files safely.",
    )
    app.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subcommands = app.add_subparsers(dest="command", required=True)
    download = subcommands.add_parser("download", help="Run a bounded JSON manifest")
    download.add_argument("manifest", type=Path)
    download.add_argument("--output-dir", type=Path, required=True)
    download.add_argument("--workers", type=int, default=3)
    download.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES)
    download.add_argument("--timeout", type=float, default=10)
    download.add_argument("--format", choices=("text", "json"), default="text")
    download.add_argument(
        "--allow-loopback-http",
        action="store_true",
        help="Fixture use only: permit HTTP to literal loopback IP addresses",
    )
    return app


def main(argv=None) -> int:
    args = parser().parse_args(argv)
    try:
        entries = load_manifest(
            args.manifest, allow_loopback_http=args.allow_loopback_http
        )
        results = download_all(
            entries,
            args.output_dir,
            workers=args.workers,
            max_bytes=args.max_bytes,
            timeout=args.timeout,
            allow_loopback_http=args.allow_loopback_http,
        )
        print(render(results, args.format))
    except DownloadError as error:
        print(f"file-downloader: {error}", file=sys.stderr)
        return 2
    return 0 if all(result.status == "success" for result in results) else 1
