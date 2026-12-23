from dataclasses import dataclass
from datetime import date, datetime, time, timezone
import json
import os
from pathlib import Path
import re

from core.day_manager import behavioral_date
from core.settings import Settings, resolve_local_path
from core.storage import StorageError


CVE_ID = re.compile(r"CVE-([0-9]{4})-[0-9]{4,}")


@dataclass(frozen=True)
class LoggedCVE:
    identifier: str
    logged_at: datetime

    def day(self, reset: time) -> date:
        return behavioral_date(self.logged_at, reset)


def cve_vault(settings: Settings) -> Path:
    if settings.cve_vault is not None:
        return settings.cve_vault
    home = Path.home()
    config = Path(os.environ.get("LOCALAPPDATA", home / ".local" / "state"))
    preference = config / "VulnerabilityKB" / "settings.json"
    try:
        try:
            value = json.loads(preference.read_text(encoding="utf-8"))["vault_path"]
        except FileNotFoundError:
            return resolve_local_path(home, Path("Documents") / "VulnerabilityKB")
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Expected a vault folder")
        return resolve_local_path(home, value)
    except (KeyError, TypeError, OSError, ValueError) as error:
        raise StorageError(f"{preference}: {error}") from error


def _logged_at(path: Path) -> datetime:
    with path.open(encoding="utf-8-sig") as source:
        stats = os.fstat(source.fileno())
        if source.readline().strip() == "---":
            for line in source:
                if line.strip() == "---":
                    break
                key, _, value = line.partition(":")
                if key == "logged_at":
                    stamp = datetime.fromisoformat(value.strip().strip("'\""))
                    if stamp.tzinfo is None:
                        raise ValueError("logged_at needs a time zone")
                    return stamp.astimezone()
    # Older notes have no logged_at. Prefer Windows creation time over edit time.
    timestamp = getattr(stats, "st_birthtime", stats.st_ctime if os.name == "nt" else stats.st_mtime)
    return datetime.fromtimestamp(timestamp, timezone.utc).astimezone()


def read_logged_cves(vault: Path) -> tuple[list[LoggedCVE], list[str]]:
    root = vault / "vulnerabilities"
    entries = []
    issues = []
    try:
        for year in root.iterdir():
            if not re.fullmatch(r"[0-9]{4}", year.name) or year.resolve() != year or not year.is_dir():
                continue
            for path in year.glob("CVE-*.md"):
                match = CVE_ID.fullmatch(path.stem)
                if match is None or match[1] != year.name or path.resolve() != path or not path.is_file():
                    continue
                try:
                    entries.append(LoggedCVE(path.stem, _logged_at(path)))
                except (OSError, ValueError, OverflowError) as error:
                    issues.append(f"{path.name}: {error}")
    except FileNotFoundError:
        if root.exists():
            issues.append("The vault contents changed while the history was being read.")
    except OSError as error:
        raise StorageError(f"{root}: {error}") from error
    return sorted(entries, key=lambda entry: (entry.logged_at, entry.identifier), reverse=True), issues
