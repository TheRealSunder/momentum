from bisect import bisect_left, bisect_right
from calendar import monthrange
from configparser import ConfigParser, Error as IniError
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from uuid import UUID

from core.storage import StorageError, data_lock, read_csv, record_day, write_ini


TASK_FIELDS = {"name", "schedule", "value", "weekday", "anchor", "active_from", "enabled"}
COMPLETIONS_HEADER = ("date", "task_id", "due_date", "recorded_at")
SCHEDULES = ("daily", "weekly", "weekly_goal", "month_day", "month_weekday",
             "after_days", "after_weeks", "after_months", "once")
ONE_TIME_COMPLETIONS = "one_time_completions.csv"
DIRECT_COMPLETIONS = "direct_task_completions.csv"


@dataclass(frozen=True)
class Task:
    id: str
    name: str
    schedule: str
    value: int
    weekday: int
    anchor: date
    active_from: date
    enabled: bool = True
    archived: bool = False


@dataclass(frozen=True)
class DueTask:
    task: Task
    due_on: date
    weekly_done: int | None = None

    def status(self, day: date) -> str:
        if self.weekly_done is not None:
            return f"{self.weekly_done}/{self.task.value} this week"
        overdue = (day - self.due_on).days
        if overdue <= 0:
            return "Today" if overdue == 0 else self.due_on.isoformat()
        unit = "day" if overdue == 1 else "days"
        return f"{overdue} {unit} overdue"

    def label(self, day: date) -> str:
        if self.due_on == day and self.weekly_done is None:
            return self.task.name
        return f"{self.task.name} ({self.status(day)})"


def _validate(task: Task) -> None:
    if UUID(task.id).hex != task.id:
        raise ValueError("Invalid task ID.")
    if not task.name.strip() or "\n" in task.name or "\r" in task.name:
        raise ValueError("Enter a task name on one line.")
    if task.schedule not in SCHEDULES or not 0 <= task.weekday <= 6:
        raise ValueError("Choose a valid schedule and weekday.")
    if task.archived and task.schedule != "once":
        raise ValueError("Only one-time tasks can be archived.")
    if task.schedule == "weekly_goal" and task.value < 1:
        raise ValueError("Enter at least one completion per week.")
    maximum = {"daily": 1, "weekly": 1, "month_day": 31, "month_weekday": 5, "once": 1}.get(task.schedule)
    if task.value < 1 or (maximum is not None and task.value > maximum):
        raise ValueError(f"Enter a number from 1 to {maximum}." if maximum else
                         "Enter a positive interval.")
    if task.schedule.startswith("after_") and task.anchor > task.active_from:
        raise ValueError("The last completion date must be today or earlier.")


def _date(value: str) -> date:
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("Use a date in YYYY-MM-DD format.")
    return parsed


def _read_task_file(path: Path) -> list[Task]:
    parser = ConfigParser(interpolation=None)
    tasks = []
    try:
        with path.open(encoding="utf-8") as source:
            parser.read_file(source)
        if parser.defaults() or dict(parser["tasks"]) != {"schema_version": "1"}:
            raise ValueError("Unsupported task settings schema.")
        for key in parser.sections():
            if key == "tasks":
                continue
            section = parser[key]
            if set(section) - {"archived"} != TASK_FIELDS:
                raise ValueError(f"Invalid fields in task {key}.")
            task = Task(
                key, section["name"], section["schedule"], section.getint("value"),
                section.getint("weekday"), _date(section["anchor"]), _date(section["active_from"]),
                section.getboolean("enabled"), section.getboolean("archived", fallback=False),
            )
            _validate(task)
            tasks.append(task)
    except FileNotFoundError:
        return []
    except (OSError, UnicodeError, IniError, KeyError, ValueError) as error:
        raise StorageError(f"{path}: {error}") from error
    return tasks


def read_tasks(directory: Path) -> list[Task]:
    return _read_task_file(directory / "tasks.ini") + _read_task_file(directory / "one_time_tasks.ini")


def write_tasks(directory: Path, tasks: list[Task], *, once: bool) -> None:
    """Save one type of task settings while the caller holds the data lock."""
    parser = ConfigParser(interpolation=None)
    parser["tasks"] = {"schema_version": "1"}
    for item in tasks:
        if (item.schedule == "once") != once:
            continue
        parser[item.id] = {
            "name": item.name, "schedule": item.schedule, "value": str(item.value),
            "weekday": str(item.weekday), "anchor": item.anchor.isoformat(),
            "active_from": item.active_from.isoformat(), "enabled": str(item.enabled).lower(),
        }
        if item.archived:
            parser[item.id]["archived"] = "true"
    filename = "one_time_tasks.ini" if once else "tasks.ini"
    write_ini(directory / filename, parser)


def save_task(directory: Path, task: Task, *, expected: Task | None = None) -> None:
    _validate(task)
    with data_lock(directory):
        tasks = {item.id: item for item in read_tasks(directory)}
        if tasks.get(task.id) != expected:
            raise ValueError("This task changed. Reopen the dashboard and try again.")
        once = task.schedule == "once"
        if expected is not None and (expected.schedule == "once") != once:
            raise ValueError("Create a new task to change between one-time and recurring schedules.")
        tasks[task.id] = task
        write_tasks(directory, list(tasks.values()), once=once)


def remove_task(directory: Path, expected: Task) -> None:
    with data_lock(directory):
        tasks = {task.id: task for task in read_tasks(directory)}
        if tasks.get(expected.id) != expected:
            raise ValueError("This task changed. Select it again before removing it.")
        del tasks[expected.id]
        write_tasks(directory, list(tasks.values()), once=expected.schedule == "once")


def completion_rows(directory: Path, filename: str = "task_completions.csv") -> list[tuple[str, ...]]:
    path = directory / filename
    rows = read_csv(path, COMPLETIONS_HEADER)
    seen = set()
    try:
        for day, key, due_on, timestamp in rows:
            completed = record_day(day, timestamp)
            group = (day, key, timestamp)
            if UUID(key).hex != key or _date(due_on) > completed or group in seen:
                raise ValueError("Invalid or duplicate task completion.")
            seen.add(group)
    except ValueError as error:
        raise StorageError(f"{path}: {error}") from error
    return rows


def completed_tasks(
    rows: list[tuple[str, ...]], marks: dict[date, str],
) -> dict[str, list[date]]:
    history: dict[str, list[date]] = {}
    for day, key, _, timestamp in rows:
        completed = _date(day)
        if marks.get(completed) == timestamp:
            history.setdefault(key, []).append(completed)
    for dates in history.values():
        dates.sort()
    return history


def _add_days(day: date, days: int) -> date | None:
    ordinal = day.toordinal() + days
    return date.fromordinal(ordinal) if ordinal <= date.max.toordinal() else None


def _month_date(month_index: int, day: int, weekday: int | None = None) -> date | None:
    year, month = divmod(month_index, 12)
    if year > date.max.year:
        return None
    first_weekday, length = monthrange(year, month + 1)
    if weekday is not None:
        day = 1 + (weekday - first_weekday) % 7 + (day - 1) * 7
        if day > length:
            return None
    return date(year, month + 1, min(day, length))


def weekly_goal_progress(task: Task, day: date, completions: list[date]) -> int:
    """Count completions in the current week from a sorted history."""
    if day < task.active_from:
        return 0
    monday = day - timedelta(days=day.weekday())
    start = max(monday, task.active_from)
    return bisect_right(completions, day) - bisect_left(completions, start)


def next_due(task: Task, day: date, completions: list[date]) -> date | None:
    """Return the due date or, for a weekly goal, the next day it can be checked off."""
    if task.archived or not task.enabled or day < task.active_from:
        return None
    if task.schedule == "weekly_goal":
        if weekly_goal_progress(task, day, completions) < task.value:
            return day
        return _add_days(day, 7 - day.weekday())
    index = bisect_right(completions, day)
    last = completions[index - 1] if index else None
    if task.schedule == "once":
        return task.active_from if last is None else None
    if task.schedule.startswith("after_"):
        base = max(last, task.anchor) if last else task.anchor
        if task.schedule == "after_months":
            return _month_date(base.year * 12 + base.month - 1 + task.value, base.day)
        return _add_days(base, task.value * (7 if task.schedule == "after_weeks" else 1))

    start = task.active_from
    if last is not None and last >= start:
        if last == date.max:
            return None
        start = date.fromordinal(last.toordinal() + 1)
    if task.schedule == "daily":
        return start
    if task.schedule == "weekly":
        return _add_days(start, (task.weekday - start.weekday()) % 7)

    month_index = start.year * 12 + start.month - 1
    weekday = task.weekday if task.schedule == "month_weekday" else None
    while month_index <= date.max.year * 12 + 11:
        candidate = _month_date(month_index, task.value, weekday)
        if candidate is not None and candidate >= start:
            return candidate
        month_index += 1
    return None


def due_tasks(tasks: list[Task], day: date, history: dict[str, list[date]]) -> list[DueTask]:
    due = []
    for task in tasks:
        completions = history.get(task.id, [])
        scheduled = next_due(task, day, completions)
        if scheduled is not None and scheduled <= day:
            progress = weekly_goal_progress(task, day, completions) if task.schedule == "weekly_goal" else None
            due.append(DueTask(task, scheduled, progress))
    return sorted(due, key=lambda item: (item.weekly_done is not None, item.due_on, item.task.name.casefold()))
