from collections.abc import Iterable
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from core.settings import load_settings
from core.storage import DayState, StorageError, append_csv, read_csv, read_state, save_state
from modules.morning import (
    MORNING_HEADER, WEIGHT_HEADER, complete_morning, morning_complete, parse_weight,
)


class MorningTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.settings = load_settings(Path(directory.name))
        self.data = self.settings.data_dir
        self.day = date(2026, 12, 2)
        self.recorded_at = datetime.fromisoformat("2026-12-03T04:01:00+08:00")
        self.confirmed = {"brushing", "skincare"}

    def complete(self, weight: str = "65.20") -> str | None:
        return complete_morning(self.settings, self.day, self.confirmed, weight, self.recorded_at)

    def test_weight_uses_finite_positive_decimal_without_plausibility_bounds(self) -> None:
        for invalid in ("", "0", "-1", "-0.0", "nan", "Inf", "Infinity", "1,000", "1_2", "kg"):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                parse_weight(invalid)
        for valid in (" 65.20 ", "0.00001", "1e500"):
            with self.subTest(value=valid):
                self.assertEqual(parse_weight(valid), Decimal(valid))

    def test_missing_history_leaves_day_due_without_creating_records(self) -> None:
        self.assertFalse(morning_complete(self.data, self.day))
        self.assertFalse(self.data.exists())

    def test_incomplete_or_invalid_submission_creates_no_records(self) -> None:
        with self.assertRaises(ValueError):
            complete_morning(self.settings, self.day, {"brushing"}, "65", self.recorded_at)
        with self.assertRaises(ValueError):
            self.complete("NaN")
        self.assertFalse(self.data.exists())

    def test_completion_is_durable_and_idempotent(self) -> None:
        self.assertIsNone(self.complete())
        self.assertTrue(morning_complete(self.data, self.day))
        self.assertFalse(morning_complete(self.data, self.day.replace(day=3)))
        self.assertIsNone(self.complete("74"))
        timestamp = self.recorded_at.isoformat()
        self.assertEqual(
            read_csv(self.data / "morning.csv", MORNING_HEADER),
            [(self.day.isoformat(), habit, "done", timestamp) for habit in ("skincare", "brushing")],
        )
        self.assertEqual(
            read_csv(self.data / "weight.csv", WEIGHT_HEADER), [(self.day.isoformat(), "65.20", timestamp)]
        )
        self.assertEqual(read_state(self.data / "state.ini"), DayState(self.day, True))

    def test_missing_or_stale_cache_does_not_change_history_decision(self) -> None:
        cache = self.data / "state.ini"
        save_state(cache, DayState(self.day, True))
        self.assertFalse(morning_complete(self.data, self.day))
        self.complete()
        cache.unlink()
        self.assertTrue(morning_complete(self.data, self.day))
        save_state(cache, DayState(self.day.replace(day=3), False))
        self.assertTrue(morning_complete(self.data, self.day))

    def test_malformed_cache_is_preserved(self) -> None:
        self.data.mkdir()
        cache = self.data / "state.ini"
        original = b"broken ini"
        cache.write_bytes(original)
        self.assertIn("Morning saved", self.complete() or "")
        self.assertEqual(cache.read_bytes(), original)
        self.assertTrue(morning_complete(self.data, self.day))

    def test_failed_weight_write_leaves_day_due_and_retry_succeeds(self) -> None:
        def append(path: Path, header: tuple[str, ...], rows: Iterable[tuple[str, ...]]) -> None:
            if path.name == "weight.csv":
                raise StorageError("simulated interruption")
            append_csv(path, header, rows)

        with patch("modules.morning.append_csv", side_effect=append):
            with self.assertRaises(StorageError):
                self.complete()
        self.assertFalse(morning_complete(self.data, self.day))
        self.assertIsNone(read_state(self.data / "state.ini"))
        self.assertIsNone(self.complete())
        self.assertTrue(morning_complete(self.data, self.day))
        self.assertEqual(len(read_csv(self.data / "morning.csv", MORNING_HEADER)), 2)

    def test_orphan_weight_is_rejected_without_overwriting_history(self) -> None:
        self.data.mkdir()
        path = self.data / "weight.csv"
        original = b"date,weight_kg,recorded_at\n2026-12-02,65,2026-12-03T04:01:00+08:00\n"
        path.write_bytes(original)
        with self.assertRaises(StorageError):
            self.complete()
        self.assertEqual(path.read_bytes(), original)
        self.assertFalse((self.data / "morning.csv").exists())
