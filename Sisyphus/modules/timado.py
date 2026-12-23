import csv
from configparser import ConfigParser, Error as IniError
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

from core.day_manager import behavioral_date
from core.settings import SCHEMA_VERSION, Settings, resolve_local_path
from core.storage import StorageError, data_lock, write_ini


FIELDS = ("date", "start", "end", "module", "planned_min", "actual_min", "completed", "activity")
REQUIRED_FIELDS = ("date", "start", "end", "module", "actual_min")


@dataclass(frozen=True)
class StudySession:
    day: date
    start: datetime
    end: datetime
    module: str
    actual_minutes: Decimal
    crosses_reset: bool

    @property
    def crosses_midnight(self) -> bool:
        return self.start.date() != self.end.date()


def _duration(value: str) -> Decimal:
    try:
        duration = Decimal(value)
        if duration.is_finite() and duration >= 0:
            return duration
    except InvalidOperation:
        pass
    raise ValueError("Expected finite nonnegative minutes")


def _session(values: tuple[str, ...], reset: time) -> StudySession:
    day, start, end, module, actual = values
    calendar_date = date.fromisoformat(day)
    started = datetime.combine(calendar_date, time.fromisoformat(start))
    ended = datetime.combine(calendar_date, time.fromisoformat(end))
    if calendar_date.isoformat() != day or started.tzinfo or ended.tzinfo:
        raise ValueError("Expected a calendar date and local wall-clock times")
    if ended < started:
        ended += timedelta(days=1)
    if not module.strip():
        raise ValueError("Expected a module name")
    recorded_day = behavioral_date(started, reset)
    return StudySession(
        recorded_day, started, ended, module, _duration(actual),
        behavioral_date(ended, reset) != recorded_day,
    )


def read_study_sessions(path: Path, reset: time) -> tuple[list[StudySession], list[str]]:
    sessions = []
    issues = []
    try:
        with path.open(encoding="utf-8-sig", newline="") as source:
            reader = csv.reader(source, strict=True)
            header = next(reader, [])
            if any(header.count(field) != 1 for field in REQUIRED_FIELDS):
                raise StorageError(f"{path}: expected the Timado columns {', '.join(REQUIRED_FIELDS)}")
            indexes = tuple(header.index(field) for field in REQUIRED_FIELDS)
            last_required = max(indexes)
            try:
                for row in reader:
                    try:
                        if not last_required < len(row) <= len(header):
                            raise ValueError("Incorrect column count")
                        sessions.append(_session(tuple(row[index] for index in indexes), reset))
                    except (ValueError, OverflowError) as error:
                        issues.append(f"Line {reader.line_num}: {error}")
            except csv.Error as error:
                issues.append(f"Line {reader.line_num}: {error}. Parsing stopped.")
    except (OSError, UnicodeError, csv.Error) as error:
        raise StorageError(f"{path}: {error}") from error
    return sessions, issues


def default_study_source(settings: Settings) -> Path | None:
    path = settings.data_dir / "study.ini"
    parser = ConfigParser(interpolation=None)
    try:
        with path.open(encoding="utf-8") as source:
            parser.read_file(source)
        section = parser["study"]
        if section["schema_version"] != SCHEMA_VERSION:
            raise ValueError("Unsupported study settings schema version")
        folder = section["sessions_folder"]
        return resolve_local_path(settings.data_dir, Path(folder) / "sessions.csv") if folder else None
    except FileNotFoundError:
        return settings.timado_sessions
    except (KeyError, OSError, UnicodeError, IniError, ValueError) as error:
        raise StorageError(f"{path}: {error}") from error


def save_study_folder(data_dir: Path, folder: Path | None) -> None:
    parser = ConfigParser(interpolation=None)
    parser["study"] = {
        "schema_version": SCHEMA_VERSION,
        "sessions_folder": str(folder) if folder is not None else "",
    }
    with data_lock(data_dir):
        write_ini(data_dir / "study.ini", parser)
