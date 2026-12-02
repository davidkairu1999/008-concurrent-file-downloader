"""Verify the wheel in a clean environment outside the source working directory."""

import os
import subprocess
import tempfile
import venv
from pathlib import Path

root = Path(__file__).resolve().parents[1]
qa = root / ".qa"
qa.mkdir(exist_ok=True)
wheels = list((root / "dist").glob("*.whl"))
assert len(wheels) == 1, "Expected exactly one built wheel"
environment = Path(tempfile.mkdtemp(prefix="wheel-env-", dir=qa))
venv.EnvBuilder(with_pip=True).create(environment)
python = environment / "bin" / "python"
cwd = Path(os.environ.get("RUNNER_TEMP", str(root.parent))).resolve()
assert cwd != root and not cwd.is_relative_to(root)
subprocess.run(
    [str(python), "-I", "-m", "pip", "install", "--no-deps", str(wheels[0])],
    check=True,
    cwd=cwd,
)
subprocess.run([str(python), "-I", "-m", "pip", "check"], check=True, cwd=cwd)
check = (
    "from pathlib import Path; import file_downloader; "
    "from importlib.metadata import requires; "
    "assert not requires('project100-file-downloader'); "
    "assert 'site-packages' in str(Path(file_downloader.__file__)); "
    "print('PASS: import from installed site-packages, zero runtime dependencies')"
)
subprocess.run([str(python), "-I", "-c", check], check=True, cwd=cwd)
for command in [
    [str(python), "-I", "-m", "file_downloader"],
    [str(python), "-I", str(environment / "bin" / "file-downloader")],
]:
    subprocess.run([*command, "--version"], check=True, cwd=cwd)
subprocess.run(
    [
        str(python),
        "-I",
        str(root / "scripts" / "demo.py"),
        "--workspace",
        str(qa / "wheel-demo"),
        "--output",
        str(qa / "wheel-demo.txt"),
    ],
    check=True,
    cwd=cwd,
)
print("PASS: isolated installed-wheel console/module execution outside source checkout")
