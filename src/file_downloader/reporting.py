"""Reports omit input URLs, including their potentially sensitive query strings."""

import json
from dataclasses import asdict

from .models import Result


def report_dict(results: list[Result]) -> dict:
    successes = sum(result.status == "success" for result in results)
    return {
        "results": [asdict(result) for result in results],
        "summary": {
            "total": len(results),
            "success": successes,
            "failed": len(results) - successes,
            "bytes_received": sum(result.bytes_received for result in results),
        },
    }


def render(results: list[Result], output_format: str) -> str:
    report = report_dict(results)
    if output_format == "json":
        return json.dumps(report, allow_nan=False, indent=2)
    lines = []
    for result in results:
        lines.append(
            f"{result.status.upper()} {result.filename}: "
            f"{result.bytes_received} bytes; "
            f"{result.elapsed_seconds:.4f}s"
        )
        if result.sha256:
            lines.append(f"  SHA-256: {result.sha256}")
        if result.diagnostic:
            lines.append(f"  {result.diagnostic}")
    summary = report["summary"]
    lines.append(
        f"Summary: {summary['success']} succeeded, {summary['failed']} failed; "
        f"{summary['bytes_received']} bytes received."
    )
    return "\n".join(lines)
