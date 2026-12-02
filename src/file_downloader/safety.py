"""Small path checks; no untrusted filename is joined before validation."""

import os
import stat
from pathlib import Path


def checked_directory(path: Path) -> Path:
    path = Path(path)
    if ".." in path.parts:
        raise ValueError("Parent traversal is not permitted in the output directory.")
    path = path.absolute()
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current /= part
        info = current.lstat()
        if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
            raise ValueError("Output path must contain only existing real directories.")
    return path


def read_regular(path: Path, limit: int) -> bytes:
    path = Path(path)
    checked_directory(path.absolute().parent)
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Manifest must be a regular, unlinked file.")
    if info.st_size > limit:
        raise ValueError("Manifest exceeds its size limit.")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as stream:
        opened = os.fstat(stream.fileno())
        if (
            not stat.S_ISREG(opened.st_mode)
            or opened.st_nlink != 1
            or (info.st_dev, info.st_ino) != (opened.st_dev, opened.st_ino)
        ):
            raise ValueError("Manifest changed while it was being opened.")
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Manifest exceeds its size limit.")
    return raw


def require_absent(directory: Path, filename: str) -> None:
    checked_directory(directory)
    if any(
        entry.name.casefold() == filename.casefold() for entry in directory.iterdir()
    ):
        raise FileExistsError(
            "Destination exists or collides by case; no file was overwritten."
        )
