from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from core.day_manager import behavioral_date
from core.settings import load_settings
from core.simulator import simulate_event
from core.storage import DayState, StorageError, read_csv, read_state, save_state
from modules.evening import (
    EVENING_HEADER, HOBBIES_HEADER, REVIEWS_HEADER, HobbyEntry, evening_reviewed,
    missed_review_day, save_review, skip_missed_review,
)
from modules.morning import complete_morning


class EveningTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.settings = load_settings(Path(directory.name))
        self.data = self.settings.data_dir
        self.day = date(2026, 12, 3)
        self.next_day = date(2026, 12, 4)
        self.night = datetime.fromisoformat("2026-12-03T20:05:00+08:00")
        self.next_morning = datetime.fromisoformat("2026-12-04T08:00:00+08:00")

    def test_cutoff_midnight_and_review_status(self) -> None:
        save_review(self.settings, self.day, {}, {}, self.night)
        cases = (
            ("2026-12-03T19:59:59", self.day, "Outside the evening review window."),
            ("2026-12-03T20:00:00", self.day, "Evening already reviewed."),
            ("2026-12-04T00:00:00", self.day, "Evening already reviewed."),
            ("2026-12-04T03:59:59", self.day, "Evening already reviewed."),
            ("2026-12-04T04:00:00", self.next_day, "Outside the evening review window."),
            ("2026-12-04T20:00:00", self.next_day, "Evening review due."),
        )
        for stamp, expected_day, expected in cases:
            with self.subTest(stamp=stamp):
                local = datetime.fromisoformat(stamp)
                day = behavioral_date(local, self.settings.reset)
                self.assertEqual(day, expected_day)
                state = DayState(day, evening_complete=evening_reviewed(self.data, day))
                self.assertEqual(simulate_event("Shutdown request", local, self.settings, state), expected)

    def test_explicit_statuses_blank_minutes_zero_and_unknown(self) -> None:
        save_review(
            self.settings, self.day, {"brushing": True, "flossing": False, "skincare": None},
            {"guitar": HobbyEntry(True), "ukulele": HobbyEntry(False, "0"),
             "cooking": HobbyEntry(True, "12.5"), "photography": HobbyEntry(None)},
            self.night,
        )
        self.assertEqual(read_csv(self.data / "evening.csv", EVENING_HEADER), [
            (self.day.isoformat(), "brushing", "done", self.night.isoformat()),
            (self.day.isoformat(), "flossing", "not_done", self.night.isoformat()),
        ])
        self.assertEqual([row[1:4] for row in read_csv(self.data / "hobbies.csv", HOBBIES_HEADER)], [
            ("guitar", "true", ""), ("ukulele", "false", "0"), ("cooking", "true", "12.5"),
        ])
        self.assertEqual(read_state(self.data / "state.ini"), DayState(self.day, evening_complete=True))

    def test_invalid_minutes_does_not_write_records(self) -> None:
        entries = [HobbyEntry(True, value) for value in ("-1", "NaN", "Infinity", "abc")]
        entries.extend((HobbyEntry(None, "1"), HobbyEntry(False, "1")))
        for entry in entries:
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                save_review(self.settings, self.day, {}, {"guitar": entry}, self.night)
        self.assertFalse(self.data.exists())

    def test_blank_review_is_complete_and_repeat_save_is_idempotent(self) -> None:
        save_review(self.settings, self.day, {}, {}, self.night)
        save_review(self.settings, self.day, {"brushing": True}, {}, self.next_morning)
        self.assertTrue(evening_reviewed(self.data, self.day))
        self.assertEqual(read_csv(self.data / "reviews.csv", REVIEWS_HEADER), [
            (self.day.isoformat(), self.night.isoformat()),
        ])
        self.assertFalse((self.data / "evening.csv").exists())
        self.assertFalse((self.data / "hobbies.csv").exists())

    def test_configured_items_use_stable_ids_after_a_rename(self) -> None:
        config = self.data.parent / "config"
        config.mkdir()
        (config / "evening.txt").write_text("retainer|Night retainer\n", encoding="utf-8")
        hobby_list = config / "hobbies.txt"
        hobby_list.write_text("guitar|Acoustic guitar\n", encoding="utf-8")
        settings = load_settings(self.data.parent)
        save_review(settings, self.day, {"retainer": True}, {"guitar": HobbyEntry(True)}, self.night)
        hobby_list.write_text("guitar|Guitar practice\n", encoding="utf-8")
        settings = load_settings(self.data.parent)
        self.assertEqual(settings.hobbies[0].label, "Guitar practice")
        save_review(settings, self.next_day, {}, {"guitar": HobbyEntry(True, "10")}, self.next_morning)
        rows = read_csv(self.data / "hobbies.csv", HOBBIES_HEADER)
        self.assertEqual([row[1] for row in rows], ["guitar", "guitar"])

    def test_previous_day_review_records_actual_timestamp_and_keeps_newer_cache(self) -> None:
        path = self.data / "state.ini"
        current = DayState(self.next_day, morning_complete=True)
        save_state(path, current)
        self.assertEqual(missed_review_day(self.data, self.next_day), self.day)
        save_review(self.settings, self.day, {"brushing": True}, {}, self.next_morning)
        self.assertIsNone(missed_review_day(self.data, self.next_day))
        self.assertEqual(read_csv(self.data / "reviews.csv", REVIEWS_HEADER), [
            (self.day.isoformat(), self.next_morning.isoformat()),
        ])
        self.assertEqual(read_state(path), current)

    def test_skip_suppresses_repeat_prompt_and_survives_morning_save(self) -> None:
        skip_missed_review(self.data, self.next_day, self.day)
        complete_morning(self.settings, self.next_day, {"brushing", "skincare"}, "65", self.next_morning)
        self.assertIsNone(missed_review_day(self.data, self.next_day))
        self.assertEqual(missed_review_day(self.data, date(2026, 12, 5)), self.next_day)
        self.assertFalse(evening_reviewed(self.data, self.day))
        self.assertFalse((self.data / "reviews.csv").exists())

    def test_review_marker_failure_leaves_day_open_and_retry_replaces_unfinished_group(self) -> None:
        with patch("modules.evening.append_csv", side_effect=StorageError("interrupted")):
            with self.assertRaises(StorageError):
                save_review(self.settings, self.day, {"brushing": True},
                            {"guitar": HobbyEntry(True, "5")}, self.night)
        self.assertFalse(evening_reviewed(self.data, self.day))
        save_review(self.settings, self.day, {"brushing": False}, {}, self.night)
        self.assertEqual(read_csv(self.data / "evening.csv", EVENING_HEADER), [
            (self.day.isoformat(), "brushing", "not_done", self.night.isoformat()),
        ])
        self.assertEqual(read_csv(self.data / "hobbies.csv", HOBBIES_HEADER), [])
        self.assertTrue(evening_reviewed(self.data, self.day))

    def test_invalid_history_is_preserved_before_writing_any_file(self) -> None:
        self.data.mkdir()
        path = self.data / "hobbies.csv"
        original = b"date,hobby_id,practiced,minutes,recorded_at\n2026-12-03,guitar,true,-4,2026-12-03T20:00:00\n"
        path.write_bytes(original)
        with self.assertRaises(StorageError):
            save_review(self.settings, self.day, {"brushing": True}, {}, self.night)
        self.assertEqual(path.read_bytes(), original)
        self.assertFalse((self.data / "evening.csv").exists())
        self.assertFalse(evening_reviewed(self.data, self.day))
