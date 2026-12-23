from datetime import date, datetime, time
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import unittest
from unittest.mock import patch

from core.day_manager import behavioral_date, in_evening_window
from core.settings import SettingsError, load_settings
from core.simulator import simulate_event
from core.storage import (
    DayState, LockBusy, StorageError, append_csv, data_lock, read_csv, read_state, save_state,
)


class DayTests(unittest.TestCase):
    def test_boundary_times_and_midnight(self) -> None:
        for local_time, day, evening in [
            ("00:00:00", 2, True),
            ("03:59:59", 2, True),
            ("04:00:00", 3, False),
            ("19:59:59", 3, False),
            ("20:00:00", 3, True),
            ("23:59:59", 3, True),
        ]:
            with self.subTest(time=local_time):
                local = datetime.fromisoformat(f"2026-12-03T{local_time}+08:00")
                self.assertEqual(behavioral_date(local), date(2026, 12, day))
                self.assertEqual(in_evening_window(local), evening)

    def test_custom_boundaries(self) -> None:
        local = datetime(2026, 12, 3, 4, 30)
        self.assertEqual(behavioral_date(local, time(5)), date(2026, 12, 2))
        self.assertTrue(in_evening_window(local, time(19), time(5)))


class DirectoryTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    @unittest.skipUnless(os.name == "nt", "Windows UNC paths")
    def test_settings_reject_unc_data_and_timado_paths(self) -> None:
        config = self.directory / "config"
        config.mkdir()
        for option in ("data_dir", "timado_sessions"):
            (config / "settings.ini").write_text(
                f"[settings]\nschema_version=1\n{option}=\\\\example.invalid\\share\\sessions.csv\n",
                encoding="utf-8",
            )
            with self.subTest(option=option), self.assertRaises(SettingsError):
                load_settings(self.directory)

    def test_defaults_and_config_overrides(self) -> None:
        self.assertEqual(load_settings(self.directory).data_dir, self.directory / "data")
        config = self.directory / "config"
        config.mkdir()
        (config / "settings.ini").write_text(
            "[settings]\nschema_version=1\ndata_dir=logs\nday_reset=05:30\nevening_start=19:30\n",
            encoding="utf-8",
        )
        (config / "morning.txt").write_text(
            "skincare|Skin care\nbrushing|刷牙\n", encoding="utf-8"
        )
        settings = load_settings(self.directory)
        self.assertEqual(settings.data_dir, self.directory / "logs")
        self.assertEqual(settings.reset, time(5, 30))
        self.assertEqual(settings.evening_start, time(19, 30))
        self.assertEqual(settings.morning[1].label, "刷牙")
        self.assertEqual(len(settings.hobbies), 5)

    def test_invalid_settings_and_list(self) -> None:
        config = self.directory / "config"
        config.mkdir()
        ini = config / "settings.ini"
        for text in (
            "[settings]\nschema_version=2",
            "[settings]\nschema_version=1\nday_reset=24:00",
            "[settings]\nschema_version=1\nday_reset=20:00",
        ):
            ini.write_text(text, encoding="utf-8")
            with self.subTest(text=text), self.assertRaises(SettingsError):
                load_settings(self.directory)
        ini.unlink()
        (config / "morning.txt").write_text("skincare|Skincare\nskincare|Duplicate\n", encoding="utf-8")
        with self.assertRaises(SettingsError):
            load_settings(self.directory)

    def test_simulator_events_and_stale_state(self) -> None:
        settings = load_settings(self.directory)
        day = date(2026, 12, 3)
        full = DayState(day, morning_complete=True, evening_complete=True)
        morning = datetime(2026, 12, 3, 9)
        evening = morning.replace(hour=20)
        self.assertEqual(simulate_event("Login", morning, settings), "Morning checklist due.")
        self.assertEqual(simulate_event("Login", morning, settings, full), "Morning already complete.")
        self.assertEqual(
            simulate_event("Login", morning.replace(day=4), settings, full), "Morning checklist due."
        )
        self.assertEqual(
            simulate_event("Shutdown request", morning, settings, full),
            "Outside the evening review window.",
        )
        self.assertEqual(
            simulate_event("Shutdown request", evening, settings), "Evening review due."
        )
        self.assertEqual(
            simulate_event("Shutdown request", evening, settings, full), "Evening already reviewed."
        )
        for event in ("Sleep", "Hibernate", "Resume", "Restart"):
            self.assertEqual(
                simulate_event(event, evening, settings), "No checklist or review is due for this event."
            )

    def test_missing_malformed_and_persisted_state(self) -> None:
        path = self.directory / "state.ini"
        self.assertIsNone(read_state(path))
        path.write_text("[state]\nschema_version=1\nmorning_complete=perhaps", encoding="utf-8")
        with self.assertRaises(StorageError):
            read_state(path)
        state = DayState(date(2026, 12, 3), True, False)
        path.unlink()
        save_state(path, state)
        self.assertEqual(read_state(path), state)

    def test_atomic_state_failure_preserves_previous_bytes(self) -> None:
        path = self.directory / "state.ini"
        day = date(2026, 12, 3)
        save_state(path, DayState(day))
        original = path.read_bytes()
        with patch("core.storage.os.replace", side_effect=PermissionError("simulated")):
            with self.assertRaises(StorageError):
                save_state(path, DayState(day, True))
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(list(self.directory.iterdir()), [path])

    def test_csv_quoting_and_append(self) -> None:
        path = self.directory / "records.csv"
        header = ("id", "note")
        row = ("one", 'quoted, "text"\n第二行')
        self.assertEqual(read_csv(path, header), [])
        with data_lock(self.directory):
            append_csv(path, header, [row])
            append_csv(path, header, [("two", "")])
        self.assertEqual(read_csv(path, header), [row, ("two", "")])

    def test_malformed_csv_is_unchanged(self) -> None:
        path = self.directory / "records.csv"
        for original in (b"", b"other,note\n", b"id,note\nshort\n", b'id,note\n1,"broken'):
            path.write_bytes(original)
            with self.subTest(original=original), data_lock(self.directory):
                with self.assertRaises(StorageError):
                    append_csv(path, ("id", "note"), [("1", "valid")])
            self.assertEqual(path.read_bytes(), original)

    def test_directory_lock_excludes_second_writer_and_releases(self) -> None:
        with data_lock(self.directory):
            with self.assertRaises(LockBusy), data_lock(self.directory):
                self.fail("Second writer acquired the lock")
            with data_lock(self.directory, ".other.lock"):
                self.assertTrue(self.directory.is_dir())
        with data_lock(self.directory):
            self.assertTrue(self.directory.is_dir())
