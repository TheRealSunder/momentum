from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import call, patch
from xml.etree import ElementTree

from tools.install import AGENT, CONFIG_FILES, PROGRAM_FILES, _update_task, install, task_xml, uninstall


class ReleaseTests(unittest.TestCase):
    def test_existing_task_query_accepts_transcoded_xml(self) -> None:
        root = Path("C:/Sisyphus Test").resolve()
        sid = "S-1-5-21-1-2-3-1001"
        native_xml = task_xml(root, sid, [str(root / AGENT)])
        for encoding, output in (("utf-16", native_xml), ("utf-8", native_xml.decode("utf-16").encode("utf-8"))):
            with (
                self.subTest(encoding=encoding),
                patch("tools.install._sid", return_value=sid),
                patch("tools.install._system_exe", return_value="schtasks.exe"),
                patch("tools.install._run", return_value=CompletedProcess([], 0, output)) as run,
            ):
                _update_task(root, startup=False, shutdown=False)
                self.assertEqual(run.call_args_list, [
                    call(["schtasks.exe", "/Query", "/TN", f"Sisyphus-{sid}", "/XML"], check=False),
                    call(["schtasks.exe", "/Delete", "/TN", f"Sisyphus-{sid}", "/F"]),
                ])

    def test_power_and_startup_remain_opt_in_and_uninstall_preserves_records(self) -> None:
        with TemporaryDirectory() as directory:
            base = Path(directory)
            source = base / "source"
            destination = base / "installed"
            for file in (*PROGRAM_FILES, *CONFIG_FILES, AGENT):
                path = source / file
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(file, encoding="utf-8")
            with patch("tools.install._update_task") as task, patch("tools.install._stop"):
                install(source, destination, None, None)
                task.assert_not_called()
                (destination / "data").mkdir()
                database = destination / "data" / "weight.csv"
                database.write_bytes(b"synthetic")
                config = destination / "config" / "hobbies.txt"
                config.write_bytes(b"custom")
                install(source, destination, True, True)
                task.assert_called_once_with(destination, True, True)
                self.assertEqual(config.read_bytes(), b"custom")
                uninstall(destination)
                task.assert_called_with(destination, False, False)
                self.assertEqual(database.read_bytes(), b"synthetic")
                self.assertEqual(config.read_bytes(), b"custom")
                self.assertFalse((destination / AGENT).exists())
                self.assertFalse((destination / "main.pyw").exists())

    def test_task_registration_is_per_user_and_least_privilege(self) -> None:
        root = Path("C:/Sisyphus Test")
        exe = str(root / AGENT)
        sid = "S-1-5-21-1-2-3-1001"
        xml = ElementTree.fromstring(task_xml(root, sid, [exe, "--app", str(root), "--login"]))
        self.assertEqual(xml.findtext(".//{*}LogonTrigger/{*}UserId"), sid)
        self.assertEqual(xml.findtext(".//{*}LogonType"), "InteractiveToken")
        self.assertEqual(xml.findtext(".//{*}RunLevel"), "LeastPrivilege")
        self.assertEqual(xml.findtext(".//{*}Command"), exe)
        self.assertIn(f'"{root}"', xml.findtext(".//{*}Arguments"))
