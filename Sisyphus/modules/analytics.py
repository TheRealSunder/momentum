from calendar import monthrange
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from core.day_manager import behavioral_date
from modules.evening import HobbyEntry
from modules.power import PowerEvent


@dataclass
class HobbyTotals:
    reported: int = 0
    practiced: int = 0
    duration_count: int = 0
    minutes: Decimal = Decimal(0)
    last_practice: date | None = None

    def add(self, day: date, entry: HobbyEntry) -> None:
        self.reported += 1
        if entry.practiced:
            self.practiced += 1
            if self.last_practice is None or self.last_practice < day:
                self.last_practice = day
        if entry.minutes:
            self.duration_count += 1
            self.minutes += Decimal(entry.minutes)


def hobby_totals(
    history: dict[date, dict[str, HobbyEntry]],
) -> tuple[dict[str, HobbyTotals], dict[date, dict[str, HobbyTotals]], dict[date, dict[str, HobbyTotals]]]:
    overall: dict[str, HobbyTotals] = defaultdict(HobbyTotals)
    weekly: dict[date, dict[str, HobbyTotals]] = defaultdict(lambda: defaultdict(HobbyTotals))
    monthly: dict[date, dict[str, HobbyTotals]] = defaultdict(lambda: defaultdict(HobbyTotals))
    for day, answers in history.items():
        week = day - timedelta(days=day.weekday())
        month = day.replace(day=1)
        for hobby, entry in answers.items():
            overall[hobby].add(day, entry)
            weekly[week][hobby].add(day, entry)
            monthly[month][hobby].add(day, entry)
    return overall, weekly, monthly


def month_days(month: date) -> list[date]:
    return [month.replace(day=day) for day in range(1, monthrange(month.year, month.month)[1] + 1)]


def recent_days(end: date, count: int) -> list[date]:
    return [date.fromordinal(day) for day in range(max(1, end.toordinal() - count + 1), end.toordinal() + 1)]


def hobby_insights(history: dict[date, dict[str, HobbyEntry]], labels: dict[str, str], today: date) -> list[str]:
    latest: dict[str, date] = {}
    for day, entries in history.items():
        if day <= today:
            for hobby, entry in entries.items():
                if entry.practiced is True:
                    latest[hobby] = max(latest.get(hobby, day), day)

    insights = []
    for hobby, label in labels.items():
        last = latest.get(hobby)
        if last is None:
            continue
        since = (today - last).days
        # Today's review may still be pending. An explicit No ends the streak.
        today_entry = history.get(today, {}).get(hobby)
        pending = today_entry is None or today_entry.practiced is None
        streak = 0
        if since == 0 or (since == 1 and pending):
            cursor = last.toordinal()
            while cursor >= 1:
                entry = history.get(date.fromordinal(cursor), {}).get(hobby)
                if entry is None or entry.practiced is not True:
                    break
                streak += 1
                cursor -= 1
        if streak >= 2:
            insights.append(f"{label} · {streak}-day recorded streak")
        when = "today" if since == 0 else "1 day ago" if since == 1 else f"{since} days ago"
        insights.append(f"{label} · last recorded {when}")
    return insights


def weight_weeks(values: list[Decimal | None]) -> list[tuple[Decimal | None, int]]:
    """Summarize the last seven behavioral days and the seven before them."""
    weeks = []
    for window in (values[-7:], values[-14:-7]):
        readings = [value for value in window if value is not None]
        average = sum(value / len(readings) for value in readings) if readings else None
        weeks.append((average, len(readings)))
    return weeks


def clock_offset(value: time, reset: time) -> int:
    """Return wall-clock seconds from the configured behavioral-day start."""
    offset = (value.hour - reset.hour) * 3600 + (value.minute - reset.minute) * 60 + value.second - reset.second
    return offset % 86400


FIRST_EVENTS = frozenset({"login", "boot", "unexpected_boot", "resume"})
FINAL_EVENTS = frozenset({"suspend", "session_end_confirmed", "shutdown_started", "logoff_confirmed"})


@dataclass(frozen=True)
class ActivityDay:
    first: PowerEvent | None
    final: PowerEvent | None
    overnight_gap: timedelta | None


def activity_days(events: list[PowerEvent], reset: time) -> dict[date, ActivityDay]:
    observed: dict[date, list[PowerEvent]] = defaultdict(list)
    for item in sorted(events, key=lambda event: event.timestamp):
        observed[behavioral_date(item.timestamp, reset)].append(item)
    result = {}
    for day, items in observed.items():
        first = next((event for event in items if event.event in FIRST_EVENTS), None)
        final = next((event for event in reversed(items) if event.event in FINAL_EVENTS), None)
        # Later affirmative activity makes the earlier end unsuitable as a final anchor.
        if final is not None and any(
            event.event in FIRST_EVENTS and event.timestamp > final.timestamp for event in items
        ):
            final = None
        previous = result.get(day - timedelta(days=1)) if day > date.min else None
        gap = None
        if previous is not None and previous.final is not None and first is not None:
            gap = first.timestamp.astimezone(timezone.utc) - previous.final.timestamp.astimezone(timezone.utc)
            if gap <= timedelta():
                gap = None
        result[day] = ActivityDay(first, final, gap)
    return result
