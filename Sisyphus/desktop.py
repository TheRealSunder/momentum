"""Short-lived bridge between the Windows agent and the Electron UI."""
import ctypes
from ctypes import wintypes
from datetime import datetime, timedelta
from math import ceil
import os
from pathlib import Path
import subprocess
import sys
from time import sleep

from core.day_manager import behavioral_date, in_evening_window
from core.settings import Settings, load_settings
from modules.evening import evening_reviewed, review_tasks
from modules.morning import morning_complete

ROOT = Path(__file__).resolve().parent
AGENT = ROOT / "SisyphusDesktop.exe"
ELECTRON = ROOT / "node_modules/electron/dist/electron.exe"
CLASS = "SisyphusElectronAgent.1"


def agent_args(login: bool = False) -> list[str]:
    return [str(AGENT), "--app", str(ROOT), "--python", sys.executable,
            "--data", str(ROOT / "data")] + (["--login"] if login else [])


def window() -> int:
    find = ctypes.windll.user32.FindWindowW
    find.restype = wintypes.HWND
    return find(CLASS, None)


def post(message: int, count: int = 0, value: int = 0) -> None:
    send = ctypes.windll.user32.PostMessageW
    send.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    hwnd = window()
    if hwnd:
        send(hwnd, message, count, value)


def ensure_agent() -> None:
    if window():
        return
    process = subprocess.Popen(agent_args(), cwd=ROOT, close_fds=True,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               creationflags=subprocess.CREATE_NO_WINDOW)
    # Wait only for the initial window creation, never poll in the background.
    for _ in range(60):
        if window():
            return
        if process.poll() not in (None, 0):
            break
        sleep(.05)
    raise RuntimeError("The Sisyphus Electron tray agent did not start.")


def next_delay(now: datetime, settings: Settings) -> int:
    day = behavioral_date(now, settings.reset)
    next_day = datetime.combine(day + timedelta(days=1), settings.reset).astimezone()
    evening = datetime.combine(day, settings.evening_start).astimezone()
    boundary = evening if now < evening else next_day
    return max(1, ceil(boundary.timestamp() - now.timestamp()))


def badge(root: Path, generation: int, now: datetime) -> None:
    count, delay = -1, 0
    try:
        settings = load_settings(root)
        day = behavioral_date(now, settings.reset)
        delay = next_delay(now, settings)
        directory = root / "data"
        if in_evening_window(now, settings.evening_start, settings.reset):
            if not evening_reviewed(directory, day):
                post(0x8006, day.toordinal(), generation)
        count = sum(item.weekly_done is None for item in review_tasks(directory, day))
    finally:
        post(0x8005, count, (generation << 32) | delay)


def route(root: Path, action: str, now: datetime) -> str | None:
    if action not in ("--login", "--auto-review"):
        return action
    settings = load_settings(root)
    day = behavioral_date(now, settings.reset)
    night = in_evening_window(now, settings.evening_start, settings.reset)
    if action == "--login":
        if not morning_complete(root / "data", day):
            return "--morning"
    if night and not evening_reviewed(root / "data", day):
        return "--evening"
    return None


def main(action: str) -> None:
    if action == "--ensure":
        ensure_agent()
        return
    if action == "--refresh":
        post(0x8004)
        return
    now = datetime.now().astimezone()
    if action.startswith("--task-badge="):
        badge(ROOT, int(action.split("=")[1]), now)
        return
    mode = route(ROOT, action, now)
    if mode:
        subprocess.Popen([str(ELECTRON), str(ROOT), mode], cwd=ROOT, close_fds=True,
                         env={**os.environ, "SISYPHUS_PYTHON": sys.executable})


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception as error:
        if not sys.argv[1].startswith("--task-badge="):
            if sys.argv[1] == "--ensure":
                raise
            ctypes.windll.user32.MessageBoxW(None, str(error), "Sisyphus Electron", 0x30)