"""Install, run, or remove a per-user Sisyphus installation."""

from argparse import ArgumentParser, BooleanOptionalAction
from configparser import ConfigParser, Error as ConfigError
from pathlib import Path
from shutil import copy2
from tempfile import NamedTemporaryFile, TemporaryDirectory
from xml.etree import ElementTree as ET
import csv
import os
import re
import subprocess
import sys

SOURCE = Path(__file__).resolve().parents[1]
if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))

from core.settings import load_settings, resolve_local_path
from core.storage import StorageError
from modules.power import repair_power_tail


AGENT = "SisyphusAgent.exe"
MARKER = ".sisyphus-install.ini"
TASK_NAMESPACE = "http://schemas.microsoft.com/windows/2004/02/mit/task"
PROGRAM_FILES = (
    "main.pyw", "core/day_manager.py", "core/settings.py", "core/simulator.py", "core/storage.py",
    "modules/analytics.py", "modules/cves.py", "modules/evening.py", "modules/morning.py", "modules/power.py",
    "modules/tasks.py", "modules/timado.py", "ui/dashboard.py", "ui/evening.py", "ui/login.py",
    "ui/morning.py", "ui/simulator.py", "ui/tasks.py", "ui/theme.py", "ui/today.py", "ui/today_layout.py",
    "tools/install.py",
    "README.md", "BLUEPRINT.md", "ROADMAP.md",
)
CONFIG_FILES = tuple(f"config/{name}" for name in (
    "settings.ini", "morning.txt", "evening.txt", "hobbies.txt", "reminders.txt",
))


def _write_marker(root: Path, startup: bool, shutdown: bool) -> None:
    config = ConfigParser(interpolation=None)
    config["install"] = {
        "schema_version": "1", "startup": str(startup), "allow_shutdown": str(shutdown),
    }
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=root, delete=False) as target:
        name = Path(target.name)
        config.write(target)
    try:
        os.replace(name, root / MARKER)
    finally:
        name.unlink(missing_ok=True)


def _marker(root: Path) -> tuple[bool, bool] | None:
    config = ConfigParser(interpolation=None)
    try:
        with (root / MARKER).open(encoding="utf-8") as source:
            config.read_file(source)
    except FileNotFoundError:
        return None
    section = config["install"]
    if section["schema_version"] != "1":
        raise ValueError("Unsupported installation schema.")
    return section.getboolean("startup"), section.getboolean("allow_shutdown")


def _system_exe(name: str) -> str:
    return str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / name)


def _run(args: list[str], *, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, check=check, timeout=20)


def _sid() -> str:
    result = _run([_system_exe("whoami.exe"), "/user", "/fo", "csv", "/nh"])
    row = next(csv.reader(result.stdout.decode("utf-8", errors="replace").splitlines()))
    sid = row[-1].strip()
    if not re.fullmatch(r"S-1-[0-9]+(?:-[0-9]+)+", sid):
        raise ValueError("Could not identify the current Windows user SID.")
    return sid


def agent_args(root: Path, login: bool = False, allow_shutdown: bool = False) -> list[str]:
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    if not pythonw.is_file():
        raise ValueError(f"Tkinter’s Python launcher is missing at {pythonw}")
    args = [str(root / AGENT), "--app", str(root), "--python", str(pythonw),
            "--data", str(load_settings(root).data_dir)]
    if login:
        args.append("--login")
    if allow_shutdown:
        args.append("--allow-shutdown")
    return args


def task_xml(root: Path, sid: str, args: list[str]) -> bytes:
    task = ET.Element("Task", version="1.2", xmlns=TASK_NAMESPACE)
    registration = ET.SubElement(task, "RegistrationInfo")
    ET.SubElement(registration, "Description").text = "Run the offline Sisyphus desktop agent at login."
    triggers = ET.SubElement(task, "Triggers")
    logon = ET.SubElement(triggers, "LogonTrigger")
    ET.SubElement(logon, "Enabled").text = "true"
    ET.SubElement(logon, "UserId").text = sid
    principals = ET.SubElement(task, "Principals")
    principal = ET.SubElement(principals, "Principal", id="CurrentUser")
    ET.SubElement(principal, "UserId").text = sid
    ET.SubElement(principal, "LogonType").text = "InteractiveToken"
    ET.SubElement(principal, "RunLevel").text = "LeastPrivilege"
    settings = ET.SubElement(task, "Settings")
    for key, value in (
        ("MultipleInstancesPolicy", "IgnoreNew"),
        ("DisallowStartIfOnBatteries", "false"),
        ("StopIfGoingOnBatteries", "false"),
        ("ExecutionTimeLimit", "PT0S"),
    ):
        ET.SubElement(settings, key).text = value
    actions = ET.SubElement(task, "Actions", Context="CurrentUser")
    execute = ET.SubElement(actions, "Exec")
    ET.SubElement(execute, "Command").text = args[0]
    ET.SubElement(execute, "Arguments").text = subprocess.list2cmdline(args[1:])
    ET.SubElement(execute, "WorkingDirectory").text = str(root)
    return ET.tostring(task, encoding="utf-16", xml_declaration=True)


def _update_task(root: Path, startup: bool, shutdown: bool) -> None:
    sid = _sid()
    name = f"Sisyphus-{sid}"
    executable = _system_exe("schtasks.exe")
    existing = _run([executable, "/Query", "/TN", name, "/XML"], check=False)
    if existing.returncode == 0:
        # Redirected schtasks output can retain its UTF-16 declaration in UTF-8 bytes.
        task_xml_bytes = existing.stdout
        declaration, _, body = task_xml_bytes.partition(b"?>")
        if declaration.lower().replace(b"'", b'"') == b'<?xml version="1.0" encoding="utf-16"':
            task_xml_bytes = body
        task = ET.fromstring(task_xml_bytes)
        command = task.findtext(".//{*}Exec/{*}Command")
        if command is None or Path(command).resolve() != root / AGENT:
            raise ValueError("The existing Sisyphus task belongs to another installation.")
    if startup:
        with TemporaryDirectory(prefix="sisyphus-task-") as temporary:
            xml_path = Path(temporary) / "task.xml"
            xml_path.write_bytes(task_xml(root, sid, agent_args(root, login=True, allow_shutdown=shutdown)))
            _run([executable, "/Create", "/TN", name, "/XML", str(xml_path), "/F"])
    elif existing.returncode == 0:
        _run([executable, "/Delete", "/TN", name, "/F"])


def _managed_paths(root: Path) -> list[Path]:
    paths = [root / name for name in (*PROGRAM_FILES, *CONFIG_FILES, AGENT, MARKER)]
    if any(not path.resolve().is_relative_to(root) for path in paths):
        raise ValueError("An installation path redirects outside the destination.")
    return paths


def _stop(root: Path) -> None:
    executable = root / AGENT
    if executable.is_file():
        _run([str(executable), "--stop"])


def install(source: Path, root: Path, startup: bool | None, shutdown: bool | None) -> None:
    if root == source or root in source.parents:
        raise ValueError("Choose a dedicated installation directory outside the release source.")
    _managed_paths(root)
    prior = _marker(root)
    if prior is None and root.exists() and set(path.name for path in root.iterdir()) - {"config", "data"}:
        raise ValueError("The destination contains files from another application.")
    old_startup, old_shutdown = prior or (False, False)
    startup = old_startup if startup is None else startup
    shutdown = old_shutdown if shutdown is None else shutdown
    agent = source / AGENT
    if not agent.is_file():
        agent = source / "build" / AGENT
    files = [(source / name, root / name) for name in (*PROGRAM_FILES, *CONFIG_FILES)]
    files.append((agent, root / AGENT))
    for path, _target in files:
        if not path.is_file():
            raise ValueError(f"Missing release file {path}")
    root.mkdir(parents=True, exist_ok=True)
    if prior is not None:
        _stop(root)
    # Keep ownership and the old startup flag until registration succeeds.
    _write_marker(root, old_startup or startup, shutdown)
    for path, target in files:
        if target.parent == root / "config" and target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        copy2(path, target)
    if startup or old_startup:
        _update_task(root, startup, shutdown)
    _write_marker(root, startup, shutdown)


def uninstall(root: Path) -> None:
    _managed_paths(root)
    prior = _marker(root)
    if prior is None:
        raise ValueError(f"No Sisyphus installation found at {root}")
    if prior[0]:
        _update_task(root, False, False)
    _stop(root)
    directories = set()
    for name in (*PROGRAM_FILES, AGENT):
        path = root / name
        path.unlink(missing_ok=True)
        if path.suffix in (".py", ".pyw"):
            cache = path.parent / "__pycache__"
            if cache.resolve().is_relative_to(root):
                for file in cache.glob(f"{path.stem}.*.pyc"):
                    file.unlink()
                directories.add(cache)
        directories.add(path.parent)
    (root / MARKER).unlink()
    for directory in sorted(directories - {root}, key=lambda item: len(item.parts), reverse=True):
        try:
            directory.rmdir()
        except OSError:
            pass


def main() -> int:
    default = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Sisyphus"
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("install", "uninstall", "start", "stop", "repair-power"):
        command = commands.add_parser(action)
        command.add_argument("--destination", type=Path, default=default)
        if action == "install":
            command.add_argument("--startup", action=BooleanOptionalAction)
            command.add_argument("--allow-shutdown", action=BooleanOptionalAction)
    args = parser.parse_args()
    try:
        root = resolve_local_path(Path.cwd(), args.destination)
        if args.action == "install":
            install(SOURCE, root, args.startup, args.allow_shutdown)
        elif args.action == "uninstall":
            uninstall(root)
        elif _marker(root) is None:
            raise ValueError(f"No Sisyphus installation found at {root}")
        elif args.action == "start":
            subprocess.Popen(
                agent_args(root, allow_shutdown=_marker(root)[1]), cwd=root,
                creationflags=subprocess.DETACHED_PROCESS,
            )
        elif args.action == "repair-power":
            _stop(root)
            backup = repair_power_tail(load_settings(root).data_dir)
            print(f"Backup saved at {backup}" if backup else "No interrupted tail found.")
        else:
            _stop(root)
    except (OSError, ValueError, KeyError, ConfigError, ET.ParseError, StorageError,
            subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{args.action.capitalize()} complete. {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
