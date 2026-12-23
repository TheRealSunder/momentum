from configparser import ConfigParser, Error as IniError
from dataclasses import dataclass
from datetime import time
import os
from pathlib import Path
import re


class SettingsError(ValueError):
    pass


SCHEMA_VERSION = "1"



@dataclass(frozen=True)
class Habit:
    id: str
    label: str


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    reset: time
    evening_start: time
    morning: tuple[Habit, ...]
    evening: tuple[Habit, ...]
    hobbies: tuple[Habit, ...]
    timado_sessions: Path | None = None
    cve_vault: Path | None = None


DEFAULT_LISTS = {
<<<<<<< HEAD
    "morning": (Habit("plan", "Plan the day"), Habit("stretch", "Stretch")),
    "evening": (Habit("tidy", "Tidy workspace"), Habit("reflect", "Reflect")),
    "hobbies": (Habit("art", "Drawing"), Habit("reading", "Reading")),
=======
    "morning": (Habit("skincare", "Skincare"), Habit("brushing", "Brush teeth")),
    "evening": (
        Habit("brushing", "Brush teeth"), Habit("flossing", "Floss"),
        Habit("skincare", "Skincare"), Habit("retainer", "Wear retainer"),
    ),
    "hobbies": (
        Habit("guitar", "Guitar"), Habit("ukulele", "Ukulele"),
        Habit("handwriting", "Handwriting practice"),
        Habit("photography", "Photography"), Habit("cooking", "Cooking"),
    ),
>>>>>>> origin/master
}


def _parse_time(value: str) -> time:
    if not re.fullmatch(r"[0-9]{2}:[0-9]{2}", value):
        raise ValueError(f"Expected a time in HH:MM format, got {value!r}")
    return time.fromisoformat(value)


def _require_local(path: Path) -> None:
    if os.name == "nt":
        from ctypes import windll

        if path.anchor.startswith("\\\\") or windll.kernel32.GetDriveTypeW(path.anchor) == 4:
            raise ValueError("Choose a path on a local drive.")


def resolve_local_path(base: Path, value: str | Path) -> Path:
    candidate = base / value
    _require_local(candidate)
    resolved = candidate.resolve()
    _require_local(resolved)
    return resolved


def _load_list(config_dir: Path, name: str) -> tuple[Habit, ...]:
    path = config_dir / f"{name}.txt"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return DEFAULT_LISTS[name]
    except (OSError, UnicodeError) as error:
        raise SettingsError(f"{path}: {error}") from error

    habits = {}
    for number, line in enumerate(lines, 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        habit_id, separator, label = line.strip().partition("|")
        if (
            not separator or not label.strip() or "|" in label
            or not re.fullmatch(r"[a-z][a-z0-9_]*", habit_id) or habit_id in habits
        ):
            raise SettingsError(f"{path}:{number}: expected a unique id|label")
        habits[habit_id] = Habit(habit_id, label.strip())
    return tuple(habits.values())


def load_settings(app_dir: Path) -> Settings:
    path = app_dir / "config" / "settings.ini"
    parser = ConfigParser(interpolation=None)
    try:
        try:
            with path.open(encoding="utf-8") as source:
                parser.read_file(source)
        except FileNotFoundError:
            parser.read_dict({"settings": {"schema_version": SCHEMA_VERSION}})
        section = parser["settings"]
        if section["schema_version"] != SCHEMA_VERSION:
            raise ValueError("Unsupported settings schema version")
        reset = _parse_time(section.get("day_reset", "04:00"))
        evening = _parse_time(section.get("evening_start", "20:00"))
        if reset >= evening:
            raise ValueError("day_reset must be earlier than evening_start")
        data_path = section.get("data_dir", "data").strip()
        if not data_path:
            raise ValueError("data_dir must have a path")
        data_dir = resolve_local_path(app_dir, data_path)
        timado_path = section.get("timado_sessions", "").strip()
        timado_sessions = resolve_local_path(app_dir, timado_path) if timado_path else None
        vault_path = section.get("cve_vault", "").strip()
        cve_vault = resolve_local_path(app_dir, vault_path) if vault_path else None
    except (KeyError, OSError, UnicodeError, IniError, ValueError) as error:
        raise SettingsError(f"{path}: {error}") from error
    return Settings(
        data_dir, reset, evening,
        _load_list(path.parent, "morning"),
        _load_list(path.parent, "evening"),
        _load_list(path.parent, "hobbies"),
        timado_sessions,
        cve_vault,
    )
