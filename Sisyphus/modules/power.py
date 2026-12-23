from bisect import bisect_left
import csv
from dataclasses import dataclass
from datetime import datetime
from io import StringIO
import os
from pathlib import Path
import subprocess
from xml.etree import ElementTree
from uuid import uuid4

from core.storage import StorageError, data_lock, read_csv, write_csv


POWER_HEADER = ("timestamp", "event", "source")
SYSTEM_EVENTS = {
    ("microsoft-windows-kernel-general", 12): "boot",
    ("microsoft-windows-kernel-general", 13): "shutdown_started",
    ("microsoft-windows-kernel-power", 41): "unexpected_boot",
    ("microsoft-windows-kernel-power", 42): "suspend",
    ("microsoft-windows-power-troubleshooter", 1): "resume",
    ("user32", 1074): "shutdown_or_restart_requested",
}


@dataclass(frozen=True)
class PowerEvent:
    timestamp: datetime
    event: str
    source: str


def _parse_observed(path: Path, rows: list[tuple[str, ...]]) -> list[PowerEvent]:
    events = []
    for row in rows:
        try:
            timestamp, event, source = row
            recorded_at = datetime.fromisoformat(timestamp)
            if recorded_at.utcoffset() is None or not event or not source:
                raise ValueError("Expected an offset timestamp, event, and source")
        except ValueError as error:
            raise StorageError(f"{path}: {error}") from error
        events.append(PowerEvent(recorded_at, event, source))
    return events


def read_observed_power(path: Path) -> list[PowerEvent]:
    return _parse_observed(path, read_csv(path, POWER_HEADER))


def repair_power_tail(directory: Path) -> Path | None:
    """Back up the entire file, then remove only an unterminated final append."""
    path = directory / "power.csv"
    header = b"timestamp,event,source\r\n"
    with data_lock(directory, ".power.lock"):
        try:
            original = path.read_bytes()
        except FileNotFoundError:
            return None
        except OSError as error:
            raise StorageError(f"{path}: {error}") from error
        if not original or original.endswith(b"\n"):
            return None
        complete, newline, partial = original.rpartition(b"\n")
        prefix = complete + newline
        if not prefix.startswith(header) and not (not prefix and header.startswith(partial)):
            raise StorageError(f"{path}: expected the native power header before repair")
        try:
            reader = csv.reader(StringIO(prefix.decode("utf-8"), newline=""), strict=True)
            next(reader, None)
            rows = [tuple(row) for row in reader]
            _parse_observed(path, rows)
            backup = path.with_name(f"power.csv.interrupted-{uuid4().hex}.bak")
            with backup.open("xb") as target:
                target.write(original)
                target.flush()
                os.fsync(target.fileno())
        except (OSError, UnicodeError, csv.Error) as error:
            raise StorageError(f"{path}: {error}") from error
        write_csv(path, POWER_HEADER, rows)
        return backup


def parse_system_events(xml: str) -> list[PowerEvent]:
    events = []
    seen = set()
    try:
        root = ElementTree.fromstring(xml)
        entries = [root] if root.tag.rsplit("}", 1)[-1] == "Event" else root.iterfind("./{*}Event")
        for entry in entries:
            system = entry.find("{*}System")
            if system is None:
                continue
            provider = system.find("{*}Provider")
            stamp = system.find("{*}TimeCreated")
            event_id = system.findtext("{*}EventID", "")
            if provider is None or stamp is None or not event_id.isdecimal():
                continue
            key = (provider.get("Name", "").lower(), int(event_id))
            event = SYSTEM_EVENTS.get(key)
            if event is None:
                continue
            timestamp = datetime.fromisoformat(stamp.attrib["SystemTime"].replace("Z", "+00:00"))
            if timestamp.utcoffset() is None:
                raise ValueError("System log timestamp has no offset")
            record = (key, system.findtext("{*}EventRecordID", ""), timestamp)
            if record in seen:
                continue
            seen.add(record)
            if key == ("user32", 1074):
                kind = entry.findtext(".//{*}Data[@Name='param5']", "").strip().casefold()
                event = {"restart": "restart_requested", "shutdown": "shutdown_requested",
                         "power off": "shutdown_requested"}.get(kind, event)
            events.append(PowerEvent(timestamp.astimezone(), event, "windows_system_log"))
    except (ElementTree.ParseError, KeyError, ValueError) as error:
        raise StorageError(f"Cannot read Windows System events. {error}") from error
    return events


def windows_power_history(limit: int = 5000) -> tuple[list[PowerEvent], bool]:
    if os.name != "nt":
        raise StorageError("Windows System events are available on Windows.")
    if not 1 <= limit <= 10_000:
        raise ValueError("Choose an event limit from 1 to 10,000.")
    executable = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "wevtutil.exe"
    query = (
        "*[System[(Provider[@Name='Microsoft-Windows-Kernel-General'] and (EventID=12 or EventID=13))"
        " or (Provider[@Name='Microsoft-Windows-Kernel-Power'] and (EventID=41 or EventID=42))"
        " or (Provider[@Name='Microsoft-Windows-Power-Troubleshooter'] and EventID=1)"
        " or (Provider[@Name='User32'] and EventID=1074)]]"
    )
    try:
        result = subprocess.run(
            [str(executable), "qe", "System", "/q:" + query, "/rd:true",
             "/f:xml", "/e:Events", "/uni:true", f"/c:{limit + 1}"],
            capture_output=True, timeout=15, check=True, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if not result.stdout.strip():
            return [], False
        if result.stdout.startswith((b"\xff\xfe", b"\xfe\xff")):
            xml = result.stdout.decode("utf-16")
        else:
            encoding = "utf-16-le" if b"\x00" in result.stdout[:40] else "utf-8-sig"
            xml = result.stdout.decode(encoding)
        events = parse_system_events(xml)
    except (OSError, UnicodeError, subprocess.SubprocessError) as error:
        raise StorageError(f"Could not query the Windows System log. {error}") from error
    return events[:limit], len(events) > limit


def request_windows_shutdown() -> None:
    """Ask Windows for a normal shutdown after the UI's explicit confirmation."""
    if os.name != "nt":
        raise StorageError("Shutdown is available on Windows.")
    executable = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "shutdown.exe"
    try:
        subprocess.run(
            [str(executable), "/s", "/t", "0"], capture_output=True, check=True,
            timeout=10, creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise StorageError(f"Windows could not accept the shutdown request. {error}") from error


def merge_power(observed: list[PowerEvent], recovered: list[PowerEvent]) -> list[PowerEvent]:
    """Prefer observations for matching suspend/resume events within a minute."""
    known: dict[str, list[float]] = {}
    for event in observed:
        known.setdefault(event.event, []).append(event.timestamp.timestamp())
    for times in known.values():
        times.sort()
    combined = list(dict.fromkeys(observed))
    for event in dict.fromkeys(recovered):
        times = known.get(event.event, [])
        point = event.timestamp.timestamp()
        index = bisect_left(times, point - 60)
        if event.event in ("suspend", "resume") and index < len(times) and times[index] <= point + 60:
            continue
        combined.append(event)
    return sorted(combined, key=lambda row: row.timestamp)
