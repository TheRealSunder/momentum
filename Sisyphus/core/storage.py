from collections.abc import Callable, Iterable, Iterator
from configparser import ConfigParser, Error as IniError
from contextlib import contextmanager
import csv
from dataclasses import dataclass, replace
from datetime import date, datetime
import errno
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import TextIO

from core.settings import SCHEMA_VERSION


class StorageError(RuntimeError):
    pass


class LockBusy(StorageError):
    def __init__(self, lock_path: Path) -> None:
        self.lock_path = lock_path
        super().__init__(f"{lock_path}: another Sisyphus instance holds the lock")


def _atomic_write(path: Path, write: Callable[[TextIO], None]) -> None:
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as target:
            temporary = Path(target.name)
            write(target)
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


@contextmanager
def data_lock(directory: Path, name: str = ".write.lock") -> Iterator[None]:
    """Hold an exclusive directory-scoped lock until the open file closes."""
    path = directory / name
    try:
        directory.mkdir(parents=True, exist_ok=True)
        with path.open("a+b") as lock:
            try:
                if os.name == "nt":
                    import msvcrt

                    lock.seek(0)
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as error:
                if error.errno in (errno.EACCES, errno.EAGAIN):
                    raise LockBusy(path) from error
                raise
            yield
    except OSError as error:
        raise StorageError(f"{directory}: {error}") from error


def read_csv(path: Path, header: tuple[str, ...]) -> list[tuple[str, ...]]:
    try:
        with path.open(encoding="utf-8", newline="") as source:
            reader = csv.reader(source, strict=True)
            if next(reader, None) != list(header):
                raise StorageError(f"{path}: expected header {', '.join(header)}")
            rows = []
            for row in reader:
                if len(row) != len(header):
                    raise StorageError(f"{path}:{reader.line_num}: incorrect column count")
                rows.append(tuple(row))
            return rows
    except FileNotFoundError:
        return []
    except (OSError, UnicodeError, csv.Error) as error:
        raise StorageError(f"{path}: {error}") from error


def append_csv(
    path: Path, header: tuple[str, ...], new_rows: Iterable[tuple[str, ...]]
) -> None:
    """Append with atomic replacement. The caller holds the directory lock."""
    rows = read_csv(path, header)
    additions = list(new_rows)
    if additions:
        write_csv(path, header, rows + additions)


def write_csv(path: Path, header: tuple[str, ...], rows: list[tuple[str, ...]]) -> None:
    """Replace validated records under the caller's directory lock."""
    if any(len(row) != len(header) for row in rows):
        raise StorageError(f"{path}: incorrect column count in new records")

    def write(target: TextIO) -> None:
        writer = csv.writer(target)
        writer.writerow(header)
        writer.writerows(rows)

    try:
        _atomic_write(path, write)
    except (OSError, UnicodeError, csv.Error) as error:
        raise StorageError(f"{path}: {error}") from error


@dataclass(frozen=True)
class DayState:
    day: date
    morning_complete: bool = False
    evening_complete: bool = False
    skipped_review: date | None = None


def record_day(day: str, recorded_at: str) -> date:
    parsed_day = date.fromisoformat(day)
    if parsed_day.isoformat() != day or "T" not in recorded_at:
        raise ValueError("Expected an ISO date and timestamp")
    datetime.fromisoformat(recorded_at)
    return parsed_day


def read_state(path: Path) -> DayState | None:
    parser = ConfigParser(interpolation=None)
    try:
        with path.open(encoding="utf-8") as source:
            parser.read_file(source)
        section = parser["state"]
        if section["schema_version"] != SCHEMA_VERSION:
            raise ValueError("Unsupported state schema version")
        day = date.fromisoformat(section["behavioral_date"])
        if day.isoformat() != section["behavioral_date"]:
            raise ValueError("Expected an ISO behavioral date")
        skipped = section.get("skipped_review", "")
        skipped_day = date.fromisoformat(skipped) if skipped else None
        if skipped_day is not None and skipped_day.isoformat() != skipped:
            raise ValueError("Expected an ISO skipped-review date")
        return DayState(
            day, section.getboolean("morning_complete"),
            section.getboolean("evening_complete"), skipped_day,
        )
    except FileNotFoundError:
        return None
    except (OSError, UnicodeError, IniError, KeyError, ValueError) as error:
        raise StorageError(f"{path}: {error}") from error


def write_ini(path: Path, parser: ConfigParser) -> None:
    """Atomically replace an INI file under the caller's directory lock."""
    try:
        _atomic_write(path, parser.write)
    except (OSError, UnicodeError) as error:
        raise StorageError(f"{path}: {error}") from error


def save_state(path: Path, state: DayState) -> None:
    parser = ConfigParser(interpolation=None)
    parser["state"] = {
        "schema_version": SCHEMA_VERSION,
        "behavioral_date": state.day.isoformat(),
        "morning_complete": str(state.morning_complete).lower(),
        "evening_complete": str(state.evening_complete).lower(),
    }
    if state.skipped_review is not None:
        parser["state"]["skipped_review"] = state.skipped_review.isoformat()
    write_ini(path, parser)


def cache_completion(path: Path, day: date, *, morning: bool = False, evening: bool = False) -> None:
    """Update one day's completion cache under the caller's directory lock."""
    prior = read_state(path)
    if prior is not None and prior.day > day:
        return
    state = prior if prior is not None and prior.day == day else DayState(
        day, skipped_review=prior.skipped_review if prior is not None else None,
    )
    save_state(path, replace(
        state, morning_complete=state.morning_complete or morning,
        evening_complete=state.evening_complete or evening,
    ))
