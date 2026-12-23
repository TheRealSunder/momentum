from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path
from desktop import badge
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from core.settings import load_settings
from core.storage import StorageError
from modules.evening import (
    archive_completed_tasks, complete_task, highlight_history, review_tasks, save_review, task_overview,
)
from modules.tasks import Task, next_due, read_tasks, remove_task, save_task


class RecurringTaskTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.app = Path(temporary.name)
        self.settings = load_settings(self.app)
        self.directory = self.settings.data_dir
        self.start = date(2026, 12, 1)

    def task(self, schedule: str, value: int = 1, weekday: int = 6) -> Task:
        return Task(uuid4().hex, "Change sheets", schedule, value, weekday, self.start, self.start)

    def test_calendar_schedules_keep_their_dates_after_late_completion(self) -> None:
        monday = date(2026, 12, 14)
        for schedule, value, original_due, following_due in (
            ("daily", 1, self.start, date(2026, 12, 15)),
            ("weekly", 1, date(2026, 12, 6), date(2026, 12, 20)),
            ("month_weekday", 2, date(2026, 12, 13), date(2027, 1, 10)),
        ):
            with self.subTest(schedule=schedule):
                task = self.task(schedule, value)
                self.assertEqual(next_due(task, monday, []), original_due)
                self.assertEqual(next_due(task, monday, [monday]), following_due)
        self.assertEqual(next_due(self.task("month_day", 31), monday, [date(2027, 1, 31)]),
                         date(2026, 12, 31))
        self.assertEqual(next_due(self.task("month_day", 31), date(2027, 2, 1), [date(2027, 1, 31)]),
                         date(2027, 2, 28))
        self.assertEqual(next_due(self.task("month_weekday", 5), monday, []), date(2027, 1, 31))

    def test_intervals_use_last_completion_and_only_start_reminding_when_enabled(self) -> None:
        active = date(2027, 2, 1)
        task = replace(self.task("after_months", 6), anchor=date(2026, 8, 31), active_from=active)
        self.assertIsNone(next_due(task, active - timedelta(days=1), []))
        self.assertIsNone(next_due(replace(task, enabled=False), active, []))
        self.assertEqual(next_due(task, active, []), date(2027, 2, 28))
        self.assertEqual(next_due(task, date(2027, 3, 4), [date(2027, 3, 4)]), date(2027, 9, 4))
        self.assertEqual(next_due(self.task("after_days", 3), active, []), date(2026, 12, 4))
        self.assertEqual(next_due(self.task("after_weeks", 2), active, []), date(2026, 12, 15))

    def test_weekly_goal_counts_direct_and_review_completions_on_the_same_day(self) -> None:
        task = replace(self.task("weekly_goal", 3), name="Walk the dog")
        save_task(self.directory, task)
        self.assertEqual(read_tasks(self.directory), [task])
        day = date(2026, 12, 6)
        pending, = review_tasks(self.directory, day)
        self.assertEqual(pending.label(day), "Walk the dog (0/3 this week)")

        first = datetime(2026, 12, 6, 9)
        complete_task(self.directory, task, day, first)
        with self.assertRaisesRegex(ValueError, "already recorded"):
            complete_task(self.directory, task, day, first)
        complete_task(self.directory, task, day, datetime(2026, 12, 6, 15))
        pending, = review_tasks(self.directory, day)
        self.assertEqual(pending.label(day), "Walk the dog (2/3 this week)")
        save_review(self.settings, day, {}, {}, datetime(2026, 12, 6, 20),
                    task_checks={task.id: pending.due_on})
        self.assertEqual(review_tasks(self.directory, day), [])
        self.assertEqual(task_overview(self.directory)[1], {task.id: [day, day, day]})

        monday = day + timedelta(days=1)
        reopened, = review_tasks(self.directory, monday)
        self.assertEqual(reopened.label(monday), "Walk the dog (0/3 this week)")

    def test_weekly_goal_ignores_completions_outside_current_active_week(self) -> None:
        goal = self.task("weekly_goal", 2)
        with self.assertRaises(ValueError):
            save_task(self.directory, replace(goal, value=0))
        save_task(self.directory, goal)
        complete_task(self.directory, goal, self.start, datetime(2026, 12, 1, 9))
        monday = date(2026, 12, 7)
        pending, = review_tasks(self.directory, monday)
        self.assertEqual(pending.weekly_done, 0)
        self.assertEqual(pending.due_on, monday)
        self.assertIsNone(next_due(goal, self.start - timedelta(days=1), []))
        self.assertEqual(next_due(goal, self.start, [self.start - timedelta(days=1), monday]), self.start)
        self.assertIsNone(next_due(replace(goal, enabled=False), monday, []))

    def test_unchecked_task_carries_over_and_review_marker_commits_new_records(self) -> None:
        task = self.task("daily")
        save_task(self.directory, task)
        self.assertEqual(read_tasks(self.directory), [task])
        first_night = datetime.fromisoformat("2026-12-01T20:00:00+08:00")
        save_review(self.settings, self.start, {}, {}, first_night)
        next_day = self.start + timedelta(days=1)
        pending, = review_tasks(self.directory, next_day)
        self.assertEqual(pending.label(next_day), "Change sheets (1 day overdue)")

        note = 'Made a "first batch",\nthen shared it.'
        recorded_at = datetime.fromisoformat("2026-12-03T08:00:00+08:00")
        with patch("modules.evening.append_csv", side_effect=StorageError("interrupted")):
            with self.assertRaises(StorageError):
                save_review(self.settings, next_day, {}, {}, recorded_at,
                            highlight="Unfinished note", task_checks={task.id: self.start})
        self.assertEqual(highlight_history(self.directory), {})
        self.assertEqual(review_tasks(self.directory, next_day), [pending])

        save_review(self.settings, next_day, {}, {}, recorded_at,
                    highlight=note, task_checks={task.id: self.start})
        self.assertEqual(highlight_history(self.directory), {next_day: note})
        self.assertEqual(review_tasks(self.directory, next_day), [])
        tomorrow, = review_tasks(self.directory, next_day + timedelta(days=1))
        self.assertEqual(tomorrow.due_on, next_day + timedelta(days=1))

    def test_stale_completion_and_dashboard_edit_are_rejected(self) -> None:
        task = self.task("daily")
        save_task(self.directory, task)
        paused = replace(task, enabled=False)
        save_task(self.directory, paused, expected=task)
        with self.assertRaises(ValueError):
            save_task(self.directory, replace(task, name="Stale edit"), expected=task)
        with self.assertRaises(ValueError):
            save_review(self.settings, self.start, {}, {}, datetime(2026, 12, 1, 20),
                        task_checks={task.id: self.start})
        self.assertFalse((self.directory / "reviews.csv").exists())

    def test_one_time_tasks_start_on_their_due_date_and_stay_done(self) -> None:
        today = replace(self.task("once"), name="Buy tickets")
        tomorrow = self.start + timedelta(days=1)
        later = replace(self.task("once"), name="Call venue", active_from=tomorrow)
        save_task(self.directory, today)
        save_task(self.directory, later)
        self.assertFalse((self.directory / "tasks.ini").exists())
        self.assertEqual([item.task for item in review_tasks(self.directory, self.start)], [today])
        stamp = datetime(2026, 12, 1, 16)
        with self.assertRaises(ValueError):
            complete_task(self.directory, later, self.start, stamp)
        complete_task(self.directory, today, self.start, stamp)
        with self.assertRaises(ValueError):
            complete_task(self.directory, today, self.start, stamp)
        self.assertEqual(review_tasks(self.directory, self.start), [])
        self.assertEqual([item.task for item in review_tasks(self.directory, tomorrow)], [later])
        save_review(self.settings, tomorrow, {}, {}, datetime(2026, 12, 2, 20),
                    task_checks={later.id: tomorrow})
        self.assertEqual(review_tasks(self.directory, tomorrow + timedelta(days=7)), [])
        self.assertEqual(task_overview(self.directory)[1], {today.id: [self.start], later.id: [tomorrow]})

    def test_archiving_clears_only_completed_one_time_tasks_and_keeps_history(self) -> None:
        done = self.task("once")
        pending = self.task("once")
        recurring = self.task("daily")
        for task in (done, pending, recurring):
            save_task(self.directory, task)
        stamp = datetime(2026, 12, 1, 20)
        save_review(self.settings, self.start, {}, {}, stamp,
                    task_checks={done.id: self.start, recurring.id: self.start})
        archive_completed_tasks(self.directory, self.start)
        archive_completed_tasks(self.directory, self.start)
        tasks, history = task_overview(self.directory)
        self.assertEqual(tasks, [recurring, replace(done, archived=True), pending])
        self.assertEqual(history, {done.id: [self.start], recurring.id: [self.start]})
        self.assertEqual([item.task for item in review_tasks(self.directory, self.start)], [pending])

    def test_direct_completion_advances_fixed_and_interval_tasks_without_a_review(self) -> None:
        sheets = self.task("month_weekday", 2)
        interval = replace(self.task("after_days", 7), name="Replace filter")
        day = date(2026, 12, 13)
        stamp = datetime(2026, 12, 13, 16)
        for task in (sheets, interval):
            save_task(self.directory, task)
            complete_task(self.directory, task, day, stamp)
            with self.assertRaises(ValueError):
                complete_task(self.directory, task, day, stamp)
        archive_completed_tasks(self.directory, day)
        tasks, history = task_overview(self.directory)
        self.assertEqual(tasks, [sheets, interval])
        self.assertEqual(next_due(sheets, day, history[sheets.id]), date(2027, 1, 10))
        self.assertEqual(next_due(interval, day, history[interval.id]), date(2026, 12, 20))
        self.assertEqual(review_tasks(self.directory, day), [])
        self.assertFalse((self.directory / "reviews.csv").exists())

    def test_removing_tasks_ends_their_schedules_and_keeps_completions(self) -> None:
        recurring = self.task("weekly", weekday=1)
        errand = self.task("once")
        other = self.task("daily")
        for task in (recurring, errand, other):
            save_task(self.directory, task)
        complete_task(self.directory, recurring, self.start, datetime(2026, 12, 1, 16))
        with self.assertRaises(ValueError):
            remove_task(self.directory, replace(errand, name="Stale copy"))
        remove_task(self.directory, recurring)
        self.assertEqual(read_tasks(self.directory), [other, errand])
        remove_task(self.directory, errand)
        self.assertEqual(task_overview(self.directory), ([other], {recurring.id: [self.start]}))
        future = self.start + timedelta(days=14)
        self.assertEqual([item.task for item in review_tasks(self.directory, future)], [other])

    def test_tray_count_switches_at_the_behavioral_day_reset(self) -> None:
        task = replace(self.task("once"), active_from=self.start + timedelta(days=1))
        save_task(self.directory, task)
        save_task(self.directory, self.task("weekly_goal", 2))
        before = datetime(2026, 12, 2, 3, 59, 59).astimezone()
        after = datetime(2026, 12, 2, 4, 0).astimezone()
        with patch("desktop.post") as emit:
            badge(self.app, 2, before)
            badge(self.app, 3, after)
        emit.assert_any_call(0x8005, 0, (2 << 32) | 1)
        message, count, result = emit.call_args.args
        self.assertEqual((message, count, result >> 32), (0x8005, 1, 3))
