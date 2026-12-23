from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
import re

from core.settings import Settings
from core.storage import StorageError, append_csv, cache_completion, data_lock, read_csv, record_day


MORNING_HEADER = ("date", "habit_id", "status", "recorded_at")
WEIGHT_HEADER = ("date", "weight_kg", "recorded_at")


def parse_weight(value: str) -> Decimal:
    value = value.strip()
    try:
        if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", value):
            raise InvalidOperation
        weight = Decimal(value)
        if weight.is_finite() and weight > 0:
            return weight
    except InvalidOperation:
        pass
    raise ValueError("Enter a finite weight greater than zero in kilograms.")


def _read_checks(path: Path) -> dict[tuple[date, str], set[str]]:
    checks: dict[tuple[date, str], set[str]] = {}
    try:
        for day, habit, status, timestamp in read_csv(path, MORNING_HEADER):
            group = checks.setdefault((record_day(day, timestamp), timestamp), set())
            if status != "done" or not re.fullmatch(r"[a-z][a-z0-9_]*", habit) or habit in group:
                raise ValueError("Invalid or duplicate morning confirmation")
            group.add(habit)
    except ValueError as error:
        raise StorageError(f"{path}: {error}") from error
    return checks


def _completed_weights(
    path: Path, checks: dict[tuple[date, str], set[str]]
) -> dict[date, Decimal]:
    complete = {}
    try:
        for day, weight, timestamp in read_csv(path, WEIGHT_HEADER):
            recorded_day = record_day(day, timestamp)
            parsed_weight = parse_weight(weight)
            if recorded_day in complete:
                raise ValueError(f"Duplicate weight for {day}")
            if (recorded_day, timestamp) not in checks:
                raise ValueError(f"Weight for {day} has no matching morning checklist")
            complete[recorded_day] = parsed_weight
    except ValueError as error:
        raise StorageError(f"{path}: {error}") from error
    return complete


def weight_history(directory: Path) -> dict[date, Decimal]:
    if not directory.exists():
        return {}
    with data_lock(directory):
        checks = _read_checks(directory / "morning.csv")
        return _completed_weights(directory / "weight.csv", checks)


def morning_complete(directory: Path, day: date) -> bool:
    return day in weight_history(directory)


def complete_morning(
    settings: Settings, day: date, confirmed: set[str], value: str, recorded_at: datetime
) -> str | None:
    """Save the morning once and return a warning if the cache cannot be updated."""
    habits = [habit.id for habit in settings.morning]
    if not set(habits) <= confirmed:
        raise ValueError("Confirm every checklist item before saving.")
    weight = parse_weight(value)
    directory = settings.data_dir
    morning_path = directory / "morning.csv"
    weight_path = directory / "weight.csv"
    timestamp = recorded_at.isoformat()
    with data_lock(directory):
        checks = _read_checks(morning_path)
        if day in _completed_weights(weight_path, checks):
            return None
        # Keep a matching group for weight-only mornings.
        if not habits:
            habits = ["empty_checklist"]
        pending = checks.get((day, timestamp), set())
        append_csv(
            morning_path, MORNING_HEADER,
            ((day.isoformat(), habit, "done", timestamp) for habit in habits if habit not in pending),
        )
        # A weight row is the last write and commits this checklist group.
        append_csv(weight_path, WEIGHT_HEADER, [(day.isoformat(), str(weight), timestamp)])
        try:
            cache_completion(directory / "state.ini", day, morning=True)
        except StorageError as error:
            return f"Morning saved. The state cache could not be updated.\n{error}"
    return None
