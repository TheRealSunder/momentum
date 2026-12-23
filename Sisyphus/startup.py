"""Switch between the two per-user login tasks without deleting either installation."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
import os
import subprocess
from desktop import ROOT, AGENT, ELECTRON, agent_args
from tools.install import _sid, _system_exe, task_xml

SCHEDULER = _system_exe("schtasks.exe")


def query(name: str, expected: Path) -> ET.Element | None:
    result = subprocess.run([SCHEDULER, "/Query", "/TN", name, "/XML"], capture_output=True)
    if result.returncode:
        if b"cannot find the file specified" in result.stderr.lower():
            return None
        raise RuntimeError(result.stderr.decode(errors="replace"))
    raw = result.stdout
    if raw.startswith(b"<?xml"):
        raw = raw.partition(b"?>")[2]
    task = ET.fromstring(raw)
    actions = task.findall(".//{*}Actions/*")
    if len(actions) != 1 or Path(actions[0].findtext("{*}Command", "")) != expected:
        raise ValueError(f"Unexpected executable for {name}. No changes to this task.")
    return task


def enabled(task: ET.Element | None) -> bool:
    return task is not None and task.findtext("./{*}Settings/{*}Enabled", "true") == "true"


def change(name: str, exe: Path, on: bool) -> None:
    subprocess.run([SCHEDULER, "/Change", "/TN", name, "/Enable" if on else "/Disable"], check=True)
    task = query(name, exe)
    if task is None or enabled(task) != on:
        raise RuntimeError(f"Could not verify {name}")


def switch(mode: str) -> None:
    sid = _sid()
    old_name, name = f"Sisyphus-{sid}", f"Sisyphus-Electron-{sid}"
    original = Path(os.environ["LOCALAPPDATA"]) / "Sisyphus/SisyphusAgent.exe"
    old, new = query(old_name, original), query(name, AGENT)
    if mode == "enable":
        if not all(p.is_file() for p in [AGENT, ELECTRON, ROOT / "desktop.py", ROOT / "main.js"]):
            raise FileNotFoundError("Missing Electron or agent files.")
        if new is None:
            with TemporaryDirectory() as tmp:
                xml = Path(tmp) / "login.xml"
                xml.write_bytes(task_xml(ROOT, sid, agent_args(True)))
                subprocess.run([SCHEDULER, "/Create", "/TN", name, "/XML", str(xml)], check=True)
        elif not enabled(new):
            change(name, AGENT, True)
        verified = query(name, AGENT)
        # Scheduler may normalize the trigger SID to DOMAIN\\username.
        account = subprocess.check_output([_system_exe("whoami.exe")], text=True).strip()
        if (not enabled(verified) or verified.findtext(".//{*}Principal/{*}UserId") != sid
                or verified.findtext(".//{*}LogonTrigger/{*}UserId", "").casefold() not in (sid.casefold(), account.casefold())
                or verified.findtext(".//{*}LogonTrigger/{*}Enabled", "true") != "true"
                or verified.findtext(".//{*}Exec/{*}Arguments") != subprocess.list2cmdline(agent_args(True)[1:])):
            raise ValueError("Unexpected Electron task settings. Original task left unchanged.")
        if enabled(old):
            change(old_name, original, False)
    elif mode in ("restore", "disable"):
        if mode == "restore":
            if old is None or not original.is_file():
                raise ValueError("Original installation unavailable.")
            change(old_name, original, True)
        if enabled(new):
            change(name, AGENT, False)
    print("Electron login enabled =", enabled(query(name, AGENT)))
    print("Original login enabled =", enabled(query(old_name, original)))


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("mode", choices=["enable", "disable", "restore", "status"])
    switch(parser.parse_args().mode)