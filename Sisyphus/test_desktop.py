from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import unittest
from unittest.mock import patch
from uuid import uuid4

from backend import handle
import desktop


class DesktopTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

        self.now = datetime.fromisoformat("2026-08-20T09:00:00+08:00")

    def test_login(self) -> None:
        self.assertEqual(desktop.route(self.root, "--login", self.now), "--morning")
<<<<<<< HEAD
        handle(self.root, dict(action="morning", checks=["plan", "stretch"], weight="60"), self.now)
=======
        handle(self.root, dict(action="morning", checks=["skincare", "brushing"], weight="60"), self.now)
>>>>>>> origin/master
        self.assertIsNone(desktop.route(self.root, "--login", self.now))
        night = self.now.replace(hour=20)
        self.assertEqual(desktop.route(self.root, "--login", night), "--evening")
        handle(self.root, dict(action="review", checks={}, practice={}, hygiene={}, note=""), night)
        self.assertIsNone(desktop.route(self.root, "--auto-review", night))
        self.assertIsNone(desktop.route(self.root, "--login", night.replace(day=21,hour=3)))
        self.assertEqual(desktop.route(self.root, "--login", night.replace(day=21,hour=4)), "--morning")

    def test_timer(self) -> None:
        with patch("desktop.post") as send:
            desktop.badge(self.root, 1, self.now.replace(hour=19,minute=59,second=59))
            send.assert_called_once_with(0x8005, 0, (1 << 32) | 1)
            send.reset_mock()
            desktop.badge(self.root, 2, self.now.replace(hour=20))
            self.assertEqual(send.call_args_list[0].args, (0x8006, self.now.date().toordinal(), 2))
            self.assertEqual(send.call_args_list[1].args, (0x8005, 0, (2 << 32) | 28800))

    def test_agent(self) -> None:
        (self.root / "config").mkdir()
        (self.root / "config/reminders.txt").write_text("10:00|test|Synthetic reminder\n")
        control = [str(desktop.AGENT), "--diagnostic", uuid4().hex]
        launch = control + ["--app", str(self.root), "--python", desktop.sys.executable,
                            "--data", str(self.root / "data"), "--login"]
        (self.root / "desktop.py").touch()
        process = subprocess.Popen(launch)
        try:
            for _ in range(50):
                if not subprocess.call(control + ["--test-event","timer-armed"]):
                    break
                desktop.sleep(.05)
            else:
                self.fail("Agent timer not armed")
            subprocess.run(launch, check=True, timeout=4)
            for event in ["fire","delivered","dismiss","task-badge","sleep","resume","query","cancel"]:
                subprocess.run(control + ["--test-event",event], check=True, timeout=4)
        finally:
            subprocess.run(control + ["--stop"], check=True, timeout=7)
            process.wait(timeout=5)
        self.assertFalse((self.root / "data/power.csv").exists())
