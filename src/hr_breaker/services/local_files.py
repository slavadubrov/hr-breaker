"""Read ordinary files and replace local output without following symbolic links."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def reject_link(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError(f"Refusing a symbolic link: {path.name}")
    return path


def read_text(path: Path) -> str:
    if not reject_link(path).is_file():
        raise ValueError(f"Expected a regular file: {path.name}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags), encoding="utf-8") as stream:
        return stream.read()


def write_file(path: Path, data: str | bytes) -> None:
    reject_link(path)
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        draft = Path(stream.name)
        try:
            stream.write(data.encode("utf-8") if isinstance(data, str) else data)
            stream.close()
            draft.replace(path)
        finally:
            draft.unlink(missing_ok=True)
