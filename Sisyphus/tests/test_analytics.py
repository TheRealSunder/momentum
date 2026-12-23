from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from core.settings import load_settings
from core.storage import StorageError, append_csv
from modules.analytics import activity_days, clock_offset, hobby_insights, hobby_totals, month_days, weight_weeks
from modules.cves import read_logged_cves
from modules.evening import HOBBIES_HEADER, REVIEWS_HEADER, HobbyEntry, reviewed_hobby_history
from modules.power import (
    PowerEvent, merge_power, parse_system_events, read_observed_power, repair_power_tail,
    request_windows_shutdown,
)
from modules.timado import default_study_source, read_study_sessions, save_study_folder


def _event(provider: str, number: int, record: int, timestamp: str, data: str = "") -> str:
    return (
        '<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event"><System>'
        f'<Provider Name="{provider}"/><EventID>{number}</EventID><EventRecordID>{record}</EventRecordID>'
        f'<TimeCreated SystemTime="{timestamp}"/></System>{data}</Event>'
    )


class AnalyticsTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.data = Path(directory.name)

    def test_hobbies_use_committed_rows_and_preserve_missing_duration(self) -> None:
        first = "2026-12-03T20:00:00+08:00"
        later = "2026-12-03T20:01:00+08:00"
        next_day = "2026-12-04T20:00:00+08:00"
        append_csv(self.data / "reviews.csv", REVIEWS_HEADER, [
            ("2026-12-03", later), ("2026-12-04", next_day), ("2026-12-05", "2026-12-05T20:00:00+08:00"),
        ])
        append_csv(self.data / "hobbies.csv", HOBBIES_HEADER, [
            ("2026-12-03", "cooking", "true", "8", first),
            ("2026-12-03", "guitar", "true", "", later),
            ("2026-12-04", "guitar", "false", "0", next_day),
            ("2026-12-04", "ukulele", "false", "", next_day),
        ])
        data = reviewed_hobby_history(self.data)
        self.assertEqual(data[date(2026, 12, 5)], {})
        totals, weeks, months = hobby_totals(data)
        self.assertNotIn("cooking", totals)
        self.assertEqual((totals["guitar"].reported, totals["guitar"].practiced), (2, 1))
        self.assertEqual(totals["guitar"].duration_count, 1)
        self.assertEqual(totals["guitar"].minutes, 0)
        self.assertEqual(totals["guitar"].last_practice, date(2026, 12, 3))
        self.assertEqual(totals["ukulele"].duration_count, 0)
        self.assertEqual(weeks[date(2026, 11, 30)]["guitar"].practiced, 1)
        self.assertEqual(months[date(2026, 12, 1)]["guitar"].reported, 2)
        self.assertEqual(len(month_days(date(2024, 2, 1))), 29)

    def test_system_events_keep_request_distinct_and_deduplicate(self) -> None:
        stamp = "2026-12-05T02:00:00.1234567Z"
        suspend = _event("Microsoft-Windows-Kernel-Power", 42, 1, stamp)
        restart = _event("User32", 1074, 2, stamp, '<EventData><Data Name="param5">restart</Data></EventData>')
        unknown = _event("User32", 1074, 3, stamp)
        unrelated = _event("Unrelated", 42, 4, stamp)
        recovered = parse_system_events(f"<Events>{suspend}{suspend}{restart}{unknown}{unrelated}</Events>")
        self.assertEqual([item.event for item in recovered], [
            "suspend", "restart_requested", "shutdown_or_restart_requested",
        ])
        observed = PowerEvent(recovered[0].timestamp + timedelta(seconds=15), "suspend", "win32_agent")
        merged = merge_power([observed, observed], recovered)
        self.assertEqual(len(merged), 3)
        self.assertEqual(merged[-1], observed)
        self.assertEqual(merged[0].source, "windows_system_log")

    def test_activity_gap_requires_adjacent_dates_and_end_evidence(self) -> None:
        values = [
            ("2026-12-03T20:00:00+08:00", "login"),
            ("2026-12-04T00:50:00+08:00", "shutdown_or_restart_requested"),
            ("2026-12-04T01:00:00+08:00", "session_end_confirmed"),
            ("2026-12-04T09:00:00+07:00", "boot"),
            ("2026-12-04T22:00:00+07:00", "shutdown_or_restart_requested"),
            ("2026-12-05T08:00:00+07:00", "login"),
            ("2026-12-05T20:00:00+07:00", "suspend"),
            ("2026-12-07T08:00:00+07:00", "resume"),
        ]
        events = [PowerEvent(datetime.fromisoformat(stamp), kind, "test") for stamp, kind in values]
        days = activity_days(events, time(4))
        self.assertEqual(days[date(2026, 12, 4)].overnight_gap, timedelta(hours=9))
        self.assertIsNone(days[date(2026, 12, 4)].final)
        self.assertIsNone(days[date(2026, 12, 5)].overnight_gap)
        self.assertIsNone(days[date(2026, 12, 7)].overnight_gap)

    def test_clock_offsets_keep_after_midnight_events_at_end_of_behavioral_day(self) -> None:
        self.assertEqual(clock_offset(time(23), time(4)), 19 * 3600)
        self.assertEqual(clock_offset(time(2), time(4)), 22 * 3600)
        self.assertEqual(clock_offset(time(5, 30), time(5, 30)), 0)

    def test_weight_change_uses_reported_readings_in_each_window(self) -> None:
        readings = [Decimal("64.8"), Decimal("65.2")] + [None] * 5
        readings += [Decimal("65.3"), Decimal("65.5")] + [None] * 5
        self.assertEqual(weight_weeks(readings), [(Decimal("65.4"), 2), (Decimal("65.0"), 2)])
        readings[-6] = None
        self.assertEqual(weight_weeks(readings), [(Decimal("65.3"), 1), (Decimal("65.0"), 2)])

    def test_hobby_streak_uses_only_consecutive_positive_records(self) -> None:
        today = date(2026, 12, 12)
        entry = {"guitar": HobbyEntry(True)}
        history = {today - timedelta(days=offset): entry for offset in (1, 2, 4)}
        labels = {"guitar": "Guitar", "photo": "Photography"}
        self.assertEqual(hobby_insights(history, labels, today), [
            "Guitar · 2-day recorded streak", "Guitar · last recorded 1 day ago",
        ])
        history[today] = {"guitar": HobbyEntry(False)}
        self.assertEqual(hobby_insights(history, labels, today), ["Guitar · last recorded 1 day ago"])

    def test_truncated_power_tail_recovery_keeps_full_backup(self) -> None:
        path = self.data / "power.csv"
        valid = b"timestamp,event,source\r\n2026-12-03T08:00:00+08:00,login,win32_agent\r\n"
        original = valid + b"2026-12-03T17:00:00+08:00,susp"
        path.write_bytes(original)
        with self.assertRaises(StorageError):
            read_observed_power(path)
        backup = repair_power_tail(self.data)
        self.assertIsNotNone(backup)
        self.assertEqual(backup.read_bytes(), original)
        self.assertEqual(path.read_bytes(), valid)
        self.assertIsNone(repair_power_tail(self.data))

    def test_timado_attribution_and_malformed_source_preservation(self) -> None:
        path = self.data / "sessions.csv"
        original = (
            "date,start,end,module,planned_min,actual_min,completed,activity\n"
            '2026-12-03,23:50:00,00:15:00,"Module, A",25,25,yes,\n'
            "2026-12-04,03:59:00,04:10:00,Module B,15,11,no\n"
            "2026-12-04,04:00:00,04:15:00,Module B,,15,,Unspecified\n"
            "2026-12-04,04:00:00,04:15:00,Module B,15,NaN,yes,Assessment\n"
            '2026-12-04,04:00:00,04:15:00,"unclosed'
        ).encode("utf-8")
        path.write_bytes(original)
        rows, warnings = read_study_sessions(path, time(4))
        self.assertEqual([row.day.day for row in rows], [3, 3, 4])
        self.assertTrue(rows[0].crosses_midnight)
        self.assertFalse(rows[0].crosses_reset)
        self.assertTrue(rows[1].crosses_reset)
        self.assertEqual(rows[0].module, "Module, A")
        self.assertEqual(len(warnings), 2)
        self.assertEqual(path.read_bytes(), original)

    def test_timado_imports_header_without_activity(self) -> None:
        path = self.data / "sessions.csv"
        path.write_text(
            "date,start,end,module,planned_min,actual_min,completed\n"
            "2026-12-03,20:00:00,21:30:00,Module A,90,90,yes\n",
            encoding="utf-8",
        )
        rows, warnings = read_study_sessions(path, time(4))
        self.assertEqual(warnings, [])
        self.assertEqual([row.actual_minutes for row in rows], [Decimal(90)])

    def test_cve_history_uses_logged_at_instead_of_file_order(self) -> None:
        year = self.data / "vulnerabilities" / "2026"
        year.mkdir(parents=True)
        earlier = year / "CVE-2026-9999.md"
        latest = year / "CVE-2026-1000.md"
        earlier.write_text("---\nlogged_at: '2026-12-01T12:00:00+00:00'\n---\n", encoding="utf-8")
        latest.write_text("---\nlogged_at: '2026-12-02T12:00:00+00:00'\n---\n", encoding="utf-8")
        (year / "CVE-2026-2000.md").write_text("---\nlogged_at: bad-date\n---\n", encoding="utf-8")
        (year / "CVE-2025-3000.md").write_text("Wrong year", encoding="utf-8")
        entries, issues = read_logged_cves(self.data)
        self.assertEqual([entry.identifier for entry in entries], [latest.stem, earlier.stem])
        self.assertEqual(entries[0].logged_at.timestamp(), datetime.fromisoformat("2026-12-02T12:00:00+00:00").timestamp())
        self.assertEqual(len(issues), 1)

    def test_study_folder_can_override_and_clear_the_configured_source(self) -> None:
        config = self.data / "config"
        config.mkdir()
        (config / "settings.ini").write_text(
            "[settings]\nschema_version=1\ntimado_sessions=old.csv\n",
            encoding="utf-8",
        )
        settings = load_settings(self.data)
        self.assertEqual(default_study_source(settings), self.data.resolve() / "old.csv")
        folder = self.data.resolve() / "Timado % data"
        save_study_folder(settings.data_dir, folder)
        self.assertEqual(default_study_source(load_settings(self.data)), folder / "sessions.csv")
        save_study_folder(settings.data_dir, None)
        self.assertIsNone(default_study_source(load_settings(self.data)))

    @patch("modules.power.subprocess.run")
    @patch("modules.power.os.name", "nt")
    def test_shutdown_command_is_local_with_no_force_and_zero_timeout(self, run) -> None:
        request_windows_shutdown()
        self.assertEqual(run.call_args.args[0][1:], ["/s", "/t", "0"])
