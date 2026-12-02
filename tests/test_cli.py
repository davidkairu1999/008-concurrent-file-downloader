import json
import subprocess
import sys
from pathlib import Path

import pytest

from file_downloader.cli import main
from file_downloader.models import Result
from file_downloader.reporting import render, report_dict


def test_report_formats_consistent_and_safe():
    results = [
        Result("a.txt", "success", 3, "ab" * 32, 0.25),
        Result("b.txt", "failed", 0, None, 0.5, "Socket timeout"),
    ]
    data = json.loads(render(results, "json"))
    assert data == report_dict(results)
    assert data["summary"] == {
        "total": 2,
        "success": 1,
        "failed": 1,
        "bytes_received": 3,
    }
    text = render(results, "text")
    assert "SUCCESS a.txt: 3 bytes" in text and "FAILED b.txt" in text
    assert "ab" * 32 in text and "Socket timeout" in text
    assert "https://" not in text


def test_cli_loopback_json_and_mixed_exit(tmp_path, fixture_server, capsys):
    output = tmp_path / "output"
    output.mkdir()
    manifest = tmp_path / "manifest.json"
    routes = {"/ok": (200, b"safe", [("Content-Length", "4")]), "/bad": (404, b"", [])}
    with fixture_server(routes) as (base, calls):
        manifest.write_text(
            json.dumps(
                {
                    "downloads": [
                        {"url": base + "/ok", "filename": "safe.txt"},
                        {"url": base + "/bad", "filename": "bad.txt"},
                    ]
                }
            )
        )
        code = main(
            [
                "download",
                str(manifest),
                "--output-dir",
                str(output),
                "--allow-loopback-http",
                "--format",
                "json",
            ]
        )
    stdout, stderr = capsys.readouterr()
    assert code == 1 and stderr == ""
    assert json.loads(stdout)["summary"]["success"] == 1
    assert (output / "safe.txt").read_bytes() == b"safe"
    assert len(calls) == 2


def test_cli_all_success_and_invalid_manifest(tmp_path, fixture_server, capsys):
    output = tmp_path / "output"
    output.mkdir()
    manifest = tmp_path / "manifest.json"
    with fixture_server({"/ok": (200, b"a", [])}) as (base, _):
        manifest.write_text(
            json.dumps({"downloads": [{"url": base + "/ok", "filename": "a.txt"}]})
        )
        assert (
            main(
                [
                    "download",
                    str(manifest),
                    "--output-dir",
                    str(output),
                    "--allow-loopback-http",
                ]
            )
            == 0
        )
    capsys.readouterr()
    manifest.write_text(
        '{"downloads":[{"url":"https://user:secret@example.com/path?token=secret","filename":"x"}]}'
    )
    assert main(["download", str(manifest), "--output-dir", str(output)]) == 2
    out, err = capsys.readouterr()
    assert out == "" and "secret" not in err


@pytest.mark.parametrize(
    "argv,code",
    [
        (["--help"], 0),
        (["--version"], 0),
        ([], 2),
        (["download", "x"], 2),
        (
            [
                "download",
                "x",
                "--output-dir",
                "x",
                "--workers",
                "https://example.com?secret=yes",
            ],
            2,
        ),
    ],
)
def test_parser_exits_and_does_not_echo_sensitive_arguments(argv, code, capsys):
    with pytest.raises(SystemExit) as error:
        main(argv)
    assert error.value.code == code
    assert "secret" not in capsys.readouterr().err


def test_installed_console_and_module():
    console = Path(sys.executable).parent / "file-downloader"
    for command in [[str(console)], [sys.executable, "-I", "-m", "file_downloader"]]:
        result = subprocess.run(
            [*command, "--version"], check=True, capture_output=True, text=True
        )
        assert result.stdout.strip() == "file-downloader 1.0.0"
