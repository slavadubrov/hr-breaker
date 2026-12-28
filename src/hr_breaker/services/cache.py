import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path

from hr_breaker.config import get_settings
from hr_breaker.models import ResumeSource
from hr_breaker.services.local_files import read_text, reject_link, write_file

logger = logging.getLogger(__name__)


def _cache_path(directory: Path, checksum: str) -> Path:
    if not checksum or Path(checksum).name != checksum or "\\" in checksum:
        raise ValueError("Invalid cache key")
    path = directory / f"{checksum}.json"
    if not path.resolve().is_relative_to(directory.resolve()):
        raise ValueError("Invalid cache key")
    return path


def _existing(directory: Path, checksum: str) -> Path | None:
    try:
        path = reject_link(_cache_path(directory, checksum))
    except ValueError:
        return None
    return path if path.is_file() else None


class ResumeCache:
    """File-based cache for resume sources."""

    def __init__(self):
        self.cache_dir = get_settings().cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def get(self, checksum: str) -> ResumeSource | None:
        path = _existing(self.cache_dir, checksum)
        if path is not None:
            try:
                data = json.loads(read_text(path))
                return ResumeSource(**data)
            except (OSError, KeyError, TypeError, ValueError):
                return None
        return None

    def put(self, resume: ResumeSource) -> None:
        path = _cache_path(self.cache_dir, resume.checksum)
        write_file(path, resume.model_dump_json())

    def touch(self, checksum: str) -> None:
        path = _existing(self.cache_dir, checksum)
        if path is not None:
            path.touch()

    def delete(self, checksum: str) -> None:
        path = _existing(self.cache_dir, checksum)
        if path is not None:
            path.unlink()

    def exists(self, checksum: str) -> bool:
        return _existing(self.cache_dir, checksum) is not None

    def list_all(self) -> list[ResumeSource]:
        resumes = []
        paths = sorted(
            (
                p
                for p in self.cache_dir.glob("*.json")
                if not p.is_symlink() and p.is_file()
            ),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for path in paths:
            try:
                data = json.loads(read_text(path))
                resumes.append(ResumeSource(**data))
            except (OSError, ValueError, TypeError) as exc:
                logger.warning(
                    "Skipping unreadable cache entry (%s)", type(exc).__name__
                )
        return resumes


class JobCache:
    """File-based cache for job posting texts."""

    def __init__(self):
        self.cache_dir = reject_link(get_settings().cache_dir / "jobs")
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def checksum(text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()

    def get(self, checksum: str) -> dict | None:
        path = _existing(self.cache_dir, checksum)
        if path is not None:
            try:
                return json.loads(read_text(path))
            except (OSError, ValueError, KeyError):
                return None
        return None

    def put(self, text: str, source: str | None = None) -> str:
        cs = self.checksum(text)
        path = _cache_path(self.cache_dir, cs)
        data = {
            "checksum": cs,
            "text": text,
            "source": source,
            "timestamp": datetime.now().isoformat(),
        }
        write_file(path, json.dumps(data))
        return cs

    def delete(self, checksum: str) -> None:
        path = _existing(self.cache_dir, checksum)
        if path is not None:
            path.unlink()

    def touch(self, checksum: str) -> None:
        path = _existing(self.cache_dir, checksum)
        if path is not None:
            path.touch()

    def list_all(self) -> list[dict]:
        jobs = []
        paths = sorted(
            (
                p
                for p in self.cache_dir.glob("*.json")
                if not p.is_symlink() and p.is_file()
            ),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for path in paths:
            try:
                data = json.loads(read_text(path))
                jobs.append(data)
            except (OSError, ValueError, TypeError) as exc:
                logger.warning(
                    "Skipping unreadable cache entry (%s)", type(exc).__name__
                )
        return jobs
