from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from pathlib import Path
import re

from core.settings import Settings
from core.storage import (
    DayState, StorageError, append_csv, cache_completion, data_lock, read_csv,
    read_state, record_day, save_state, write_csv,
)
from modules.tasks import (
    COMPLETIONS_HEADER, DIRECT_COMPLETIONS, ONE_TIME_COMPLETIONS, DueTask, Task, completed_tasks, completion_rows,
    due_tasks, next_due, read_tasks, write_tasks,
)


EVENING_HEADER = ("date", "habit_id", "status", "recorded_at")
HOBBIES_HEADER = ("date", "hobby_id", "practiced", "minutes", "recorded_at")
REVIEWS_HEADER = ("date", "reviewed_at")
HIGHLIGHTS_HEADER = ("date", "highlight", "recorded_at")


@dataclass(frozen=True)
class HobbyEntry:
    practiced: bool | None
    minutes: str = ""


def _minutes(entry: HobbyEntry) -> str:
    value = entry.minutes.strip()
    if not value:
        return ""
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value):
        raise ValueError("Enter a nonnegative number of minutes or leave it blank.")
    if entry.practiced is None:
        raise ValueError("Select a practice status to record minutes.")
    if entry.practiced is False and value.strip("0."):
        raise ValueError("Use zero or leave minutes blank for an activity you did not practice.")
    return value


def _review_marks(path: Path) -> dict[date, str]:
    result = {}
    try:
        for day, timestamp in read_csv(path, REVIEWS_HEADER):
            parsed = record_day(day, timestamp)
            if parsed in result:
                raise ValueError(f"Duplicate review for {day}")
            result[parsed] = timestamp
    except ValueError as error:
        raise StorageError(f"{path}: {error}") from error
    return result


def evening_reviewed(directory: Path, day: date) -> bool:
    if not directory.exists():
        return False
    with data_lock(directory):
        return day in _review_marks(directory / "reviews.csv")


def missed_review_day(directory: Path, login_day: date) -> date | None:
    if login_day == date.min:
        return None
    previous = login_day - timedelta(days=1)
    if not directory.exists():
        return previous
    with data_lock(directory):
        if previous in _review_marks(directory / "reviews.csv"):
            return None
        try:
            state = read_state(directory / "state.ini")
        except StorageError:
            return previous
        return None if state is not None and state.skipped_review == previous else previous


def skip_missed_review(directory: Path, login_day: date, review_day: date) -> None:
    if login_day - review_day != timedelta(days=1):
        raise ValueError("Only the previous behavioral day can be skipped from login.")
    with data_lock(directory):
        path = directory / "state.ini"
        prior = read_state(path)
        if prior is None:
            prior = DayState(login_day)
        save_state(path, replace(prior, skipped_review=review_day))


def _detail_rows(path: Path, header: tuple[str, ...]) -> list[tuple[str, ...]]:
    rows = read_csv(path, header)
    seen = set()
    try:
        for day, item, status, *fields in rows:
            timestamp = fields[-1]
            key = (record_day(day, timestamp), item, timestamp)
            if key in seen or not re.fullmatch(r"[a-z][a-z0-9_]*", item):
                raise ValueError("Invalid or duplicate review item")
            seen.add(key)
            if header == HOBBIES_HEADER:
                if status not in ("true", "false"):
                    raise ValueError("Invalid hobby practice status")
                _minutes(HobbyEntry(status == "true", fields[0]))
            elif status not in ("done", "not_done"):
                raise ValueError("Invalid evening hygiene status")
    except ValueError as error:
        raise StorageError(f"{path}: {error}") from error
    return rows


def reviewed_hobby_history(directory: Path) -> dict[date, dict[str, HobbyEntry]]:
    if not directory.exists():
        return {}
    with data_lock(directory):
        marks = _review_marks(directory / "reviews.csv")
        history: dict[date, dict[str, HobbyEntry]] = {day: {} for day in marks}
        for day, hobby, practiced, minutes, recorded_at in _detail_rows(
            directory / "hobbies.csv", HOBBIES_HEADER
        ):
            parsed = date.fromisoformat(day)
            if marks.get(parsed) == recorded_at:
                history[parsed][hobby] = HobbyEntry(practiced == "true", minutes)
        return history


def _highlight_rows(path: Path) -> list[tuple[str, ...]]:
    rows = read_csv(path, HIGHLIGHTS_HEADER)
    seen = set()
    try:
        for day, note, timestamp in rows:
            key = (record_day(day, timestamp), timestamp)
            if key in seen or not note.strip():
                raise ValueError("Empty or duplicate daily highlight.")
            seen.add(key)
    except ValueError as error:
        raise StorageError(f"{path}: {error}") from error
    return rows


JOURNAL_HEADER = ("date", "highlight", "rating", "source", "recorded_at")


def _score(value: int | None) -> str:
    if value is None:
        return ""
    if type(value) is not int or not 0 <= value <= 5:
        raise ValueError("Choose a whole number from 0 to 5.")
    return str(value)


def _journal_rows(path: Path) -> list[tuple[str, ...]]:
    rows = read_csv(path, JOURNAL_HEADER)
    try:
        for day, _, rating, source, timestamp in rows:
            record_day(day, timestamp)
            if rating not in ("", "0", "1", "2", "3", "4", "5") or source not in ("review", "edit"):
                raise ValueError("Invalid rating or source.")
    except ValueError as error:
        raise StorageError(f"{path}: {error}") from error
    return rows


def journal_history(directory: Path) -> dict[date, dict]:
    if not directory.exists():
        return {}
    with data_lock(directory):
        marks = _review_marks(directory / "reviews.csv")
        entries = {
            date.fromisoformat(day): dict(note=note, rating=None)
            for day, note, timestamp in _highlight_rows(directory / "highlights.csv")
            if marks.get(date.fromisoformat(day)) == timestamp
        }
        # Edits stand alone. Review entries only take effect after the review commits.
        for day, note, rating, source, timestamp in _journal_rows(directory / "journal_v1.csv"):
            key = date.fromisoformat(day)
            if source == "review" and marks.get(key) != timestamp:
                continue
            if note or rating:
                entries[key] = dict(note=note, rating=int(rating) if rating else None)
            else:
                entries.pop(key, None)
        return entries


def highlight_history(directory: Path) -> dict[date, str]:
    return {day: entry["note"] for day, entry in journal_history(directory).items() if entry["note"]}


def edit_highlight(directory: Path, day: date, note: str, rating: int | None, now: datetime) -> None:
    row = (day.isoformat(), note.strip(), _score(rating), "edit", now.isoformat())
    with data_lock(directory):
        path = directory / "journal_v1.csv"
        write_csv(path, JOURNAL_HEADER, _journal_rows(path) + [row])


def task_overview(directory: Path) -> tuple[list[Task], dict[str, list[date]]]:
    if not directory.exists():
        return [], {}
    with data_lock(directory):
        tasks = read_tasks(directory)
        marks = _review_marks(directory / "reviews.csv")
        history = _task_history(directory, completion_rows(directory), marks)
        return tasks, history


def _task_history(
    directory: Path, review_rows: list[tuple[str, ...]], marks: dict[date, str],
    *, direct_rows: list[tuple[str, ...]] | None = None,
) -> dict[str, list[date]]:
    history = completed_tasks(review_rows, marks)
    if direct_rows is None:
        direct_rows = completion_rows(directory, DIRECT_COMPLETIONS)
    for rows in (completion_rows(directory, ONE_TIME_COMPLETIONS), direct_rows):
        for day, key, _, _ in rows:
            history.setdefault(key, []).append(date.fromisoformat(day))
    for dates in history.values():
        dates.sort()
    return history


def complete_task(directory: Path, expected: Task, day: date, recorded_at: datetime) -> None:
    with data_lock(directory):
        tasks = {task.id: task for task in read_tasks(directory)}
        if tasks.get(expected.id) != expected:
            raise ValueError("This task changed. Select it again before marking it done.")
        marks = _review_marks(directory / "reviews.csv")
        direct_rows = completion_rows(directory, DIRECT_COMPLETIONS)
        history = _task_history(directory, completion_rows(directory), marks, direct_rows=direct_rows)
        due = next_due(expected, day, history.get(expected.id, []))
        if due is None or due > day:
            raise ValueError("This task is no longer open for completion.")
        row = (day.isoformat(), expected.id, due.isoformat(), recorded_at.isoformat())
        if any((completed, key, stamp) == (row[0], row[1], row[3])
               for completed, key, _, stamp in direct_rows):
            raise ValueError("This completion was already recorded.")
        write_csv(directory / DIRECT_COMPLETIONS, COMPLETIONS_HEADER, direct_rows + [row])


def archive_completed_tasks(directory: Path, day: date) -> None:
    with data_lock(directory):
        tasks = read_tasks(directory)
        marks = _review_marks(directory / "reviews.csv")
        history = _task_history(directory, completion_rows(directory), marks)
        archived = [
            replace(task, archived=True)
            if task.schedule == "once" and any(done <= day for done in history.get(task.id, ()))
            else task
            for task in tasks
        ]
        if archived != tasks:
            write_tasks(directory, archived, once=True)


def review_tasks(directory: Path, day: date) -> list[DueTask]:
    tasks, history = task_overview(directory)
    return due_tasks(tasks, day, history)


def save_review(
    settings: Settings,
    day: date,
    hygiene: dict[str, bool | None],
    hobbies: dict[str, HobbyEntry],
    recorded_at: datetime,
    *,
    highlight: str = "",
    rating: int | None = None,
    task_checks: dict[str, date] | None = None,
) -> str | None:
    """Save one review and return a warning if the completion cache cannot be updated."""
    if hygiene.keys() - {habit.id for habit in settings.evening}:
        raise ValueError("An unrecognized hygiene item was submitted.")
    hobby_names = {habit.id: habit.label for habit in settings.hobbies}
    if hobbies.keys() - hobby_names.keys():
        raise ValueError("An unrecognized hobby was submitted.")

    day_text = day.isoformat()
    timestamp = recorded_at.isoformat()
    evening = [
        (day_text, habit, "done" if done else "not_done", timestamp)
        for habit, done in hygiene.items() if done is not None
    ]
    practice = []
    for hobby, entry in hobbies.items():
        try:
            minutes = _minutes(entry)
        except ValueError as error:
            raise ValueError(f"{hobby_names[hobby]}. {error}") from error
        if entry.practiced is not None:
            practice.append((day_text, hobby, str(entry.practiced).lower(), minutes, timestamp))

    directory = settings.data_dir
    with data_lock(directory):
        reviews_path = directory / "reviews.csv"
        marks = _review_marks(reviews_path)
        if day in marks:
            return None
        highlight = highlight.strip()
        highlights = [(day_text, highlight, _score(rating), "review", timestamp)]
        task_rows = completion_rows(directory)
        checks = task_checks or {}
        if checks:
            current = {
                item.task.id: item.due_on for item in
                due_tasks(read_tasks(directory), day, _task_history(directory, task_rows, marks))
            }
            if any(current.get(key) != due_on for key, due_on in checks.items()):
                raise ValueError("A checked task changed. Reopen the review and try again.")
        completions = [(day_text, key, due_on.isoformat(), timestamp) for key, due_on in checks.items()]
        evening_path = directory / "evening.csv"
        hobbies_path = directory / "hobbies.csv"
        highlights_path = directory / "journal_v1.csv"
        validated = [
            (evening_path, EVENING_HEADER, evening, _detail_rows(evening_path, EVENING_HEADER)),
            (hobbies_path, HOBBIES_HEADER, practice, _detail_rows(hobbies_path, HOBBIES_HEADER)),
            (highlights_path, JOURNAL_HEADER, highlights, _journal_rows(highlights_path)),
            (directory / "task_completions.csv", COMPLETIONS_HEADER, completions, task_rows),
        ]
        for path, header, additions, rows in validated:
            # A retry can replace an unfinished group with the same recording timestamp.
            retained = [row for row in rows if (row[0], row[-1]) != (day_text, timestamp)
                        or (path == highlights_path and row[3] == "edit")]
            if additions or len(retained) != len(rows):
                write_csv(path, header, retained + additions)
        append_csv(reviews_path, REVIEWS_HEADER, [(day_text, timestamp)])
        try:
            cache_completion(directory / "state.ini", day, evening=True)
        except StorageError as error:
            return f"Review saved. The state cache could not be updated.\n{error}"
    return None