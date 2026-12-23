"""One JSON request per process. All writes use this copy's data directory."""
from dataclasses import asdict, replace
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import sys
from uuid import uuid4

from core.day_manager import behavioral_date
from core.settings import DEFAULT_LISTS, load_settings
from core.storage import _atomic_write, data_lock
from modules import evening, morning, tasks, cves, timado


def save_list(root: Path, name: str, items: list[dict]) -> None:
    if name not in DEFAULT_LISTS:
        raise ValueError("Unknown list.")
    path = root / "config" / f"{name}.txt"
    with data_lock(root / "data"):
        current = {h.id: h.label for h in getattr(load_settings(root), name)}
        labels = set()
        lines = []
        for item in items:
            key = item.get("id")
            label = item["label"].strip()
            if not label or "|" in label or label.splitlines() != [label]:
                raise ValueError("Enter a single line without the | character.")
            if label.casefold() in labels:
                raise ValueError(f"Use a different name for the second {label}.")
            labels.add(label.casefold())
            if key is None:
                key = "item_" + uuid4().hex
            elif key not in current:
                raise ValueError("Invalid or duplicate item. Reopen the list.")
            else:
                del current[key]
            lines.append(f"{key}|{label}\n")
        if path.exists():
            lines.extend(line + "\n" for line in path.read_text(encoding="utf-8").splitlines()
                         if line.lstrip().startswith("#"))
        if name == "hobbies":
            # Keep retired IDs readable in the journal without adding them to reviews.
            lines.extend(f"# retired {key}|{label}\n" for key, label in current.items())
        _atomic_write(path, lambda file: file.writelines(lines))


def retired_hobbies(root: Path) -> dict:
    path = root / "config" / "hobbies.txt"
    if not path.exists():
        return {}
    return dict(line.removeprefix("# retired ").split("|", 1)
                for line in path.read_text(encoding="utf-8").splitlines()
                if line.startswith("# retired ") and "|" in line)


def handle(root: Path, request: dict, now: datetime) -> dict:
    settings = replace(load_settings(root), data_dir=root / "data")
    directory = settings.data_dir
    today = behavioral_date(now, settings.reset)
    action = request["action"]
    if action == "study":
        entries, issues = timado.read_study_sessions(Path(request["file"]), settings.reset)
        return dict(rows=[[s.day, s.module, f"{s.actual_minutes} min"] for s in entries], issues=issues)
    if action == "vault":
        entries, issues = cves.read_logged_cves(Path(request["file"]))
        return dict(rows=[[s.day(settings.reset), s.identifier] for s in entries], issues=issues)
    if action == "history":
        return dict(weights={str(d): w for d, w in morning.weight_history(directory).items()},
                    hobbies={str(d): {key: asdict(v) for key, v in values.items()}
                             for d, values in evening.reviewed_hobby_history(directory).items()},
                    notes={str(d): v for d, v in evening.highlight_history(directory).items()})

    day = date.fromisoformat(request.get("day") or str(today))
    if day > today or (action not in ("load", "highlight", "save-list") and day != today and
                       not (action == "review" and day == today - timedelta(days=1))):
        raise ValueError("The day has changed. Reopen Today before saving.")
    warning = None
    if action == "save-list":
        save_list(root, request["list"], request["items"])
        settings = replace(load_settings(root), data_dir=directory)
    elif action == "highlight":
        evening.edit_highlight(directory, day, request["note"], request.get("rating"), now)
    elif action == "morning":
        warning = morning.complete_morning(settings, day, set(request["checks"]), request["weight"], now)
    elif action == "review":
        warning = evening.save_review(settings, day, request["hygiene"],
                    {k: evening.HobbyEntry(**v) for k, v in request["practice"].items()}, now,
                    highlight=request["note"].strip(), rating=request.get("rating"),
                    task_checks={k: date.fromisoformat(v) for k, v in request["checks"].items()})
    elif action in ("save", "delete", "done"):
        old = next((t for t in tasks.read_tasks(directory) if t.id == request.get("id")), None)
        if request.get("id") and not old:
            raise ValueError("This task no longer exists.")
        if action == "save":
            task = tasks.Task(old.id if old else uuid4().hex, request["name"].strip(),
                              request["schedule"], int(request["value"]), int(request["weekday"]),
                              date.fromisoformat(request["anchor"]), date.fromisoformat(request["start"]),
                              request["enabled"])
            tasks.save_task(directory, task, expected=old)
        elif action == "delete":
            tasks.remove_task(directory, old)
        else:
            evening.complete_task(directory, old, day, now)
    elif action != "load":
        raise ValueError("Unknown action.")
    items, history = evening.task_overview(directory)
    due = {i.task.id: i for i in tasks.due_tasks(items, day, history)}
    rows = []
    for t in items:
        dates = history.get(t.id, [])
        rows.append(dict(**asdict(t), due=due[t.id].due_on if t.id in due else None,
                         status=due[t.id].status(day) if t.id in due else "",
                         count=dates.count(day), last=dates[-1] if dates else None))
    journal = evening.journal_history(directory)
    first = min(day.replace(day=1), day - timedelta(days=day.weekday()))
    last = day + timedelta(days=6 - day.weekday())
    visible = {str(d): entry for d, entry in journal.items()
               if first <= d and (d <= last or (d.year, d.month) == (day.year, day.month))}
    return dict(today=today, day=day, tasks=rows, warning=warning, entries=visible,
                weight=morning.weight_history(directory).get(day),
                reviewed=evening.evening_reviewed(directory, day),
                note=journal.get(day, {}).get("note"),
                retired=retired_hobbies(root),
                lists={k: [asdict(h) for h in getattr(settings, k)]
                       for k in ("morning", "evening", "hobbies")})


if __name__ == "__main__":
    try:
        root = Path(__file__).resolve().parent
        if len(sys.argv) == 2:
            root = Path(sys.argv[1])
        result = handle(root, json.load(sys.stdin), datetime.now().astimezone())
    except Exception as error:
        result = {"error": str(error)}
    print(json.dumps(result, default=str))