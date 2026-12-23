import os
import sys
import csv
import json
import math
import time
import queue
import shutil
<<<<<<< HEAD
=======
import tempfile
>>>>>>> origin/master
import secrets
import threading
import datetime as dt
from pathlib import Path
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

# ----------------------------------------------------------------------------
# Paths
# ----------------------------------------------------------------------------
if getattr(sys, "frozen", False):  # PyInstaller: keep data next to the .exe
    APP_DIR = Path(sys.executable).resolve().parent
else:
    APP_DIR = Path(__file__).resolve().parent
DEFAULT_MUSIC = APP_DIR / "focus.mp3"
DATA_DIR = APP_DIR / "data"
LOG_FILE = DATA_DIR / "sessions.csv"
SETTINGS_FILE = DATA_DIR / "settings.json"
MODULES_FILE = DATA_DIR / "modules.txt"
SECTIONS_FILE = DATA_DIR / "sections.json"
META_FILE = DATA_DIR / "module_meta.json"
ALLOW_FILE = DATA_DIR / "allowlist.txt"
BLOCK_FILE = DATA_DIR / "blocklist.txt"
SERVER_FILE = DATA_DIR / "server.json"
BROWSE_LOG = DATA_DIR / "browsing.csv"
EVENTS_LOG = DATA_DIR / "browser_events.csv"

FIELDS = ["date", "start", "end", "module", "planned_min", "actual_min",
          "completed", "activity", "section"]
BROWSE_FIELDS = ["date", "time", "session_id", "module", "activity", "host", "secs"]
EVENT_FIELDS = ["date", "time", "session_id", "module", "activity", "type",
                "host", "detail"]

# ----------------------------------------------------------------------------
# Palette & look
# ----------------------------------------------------------------------------
BACKGROUND = "#2c323e"
PANEL = "#393f4e"
FIELD = "#303643"
BORDER = "#4b5569"
HOVER = "#454e60"
TEXT = "#eceff4"
MUTED = "#b7c2d4"
DISABLED = "#929fb4"
DARK_INK = "#242936"

ORANGE = "#d08770"
YELLOW = "#ebcb8b"
GREEN = "#a3be8c"
PURPLE = "#b48ead"
SEA_GREEN = "#8fbcbb"
CYAN = "#88c0d0"
FROST = "#81a1c1"
BLUE = "#5e81ac"
SALMON = "#fc6e68"

<<<<<<< HEAD
SECTION_COLORS = {"Study": FROST, "Projects": SEA_GREEN, "Reading": YELLOW}
=======
SECTION_COLORS = {"CPTS": FROST, "INE": SEA_GREEN, "Security+": YELLOW}
>>>>>>> origin/master
SUBSECTION_COLORS = (CYAN, GREEN, YELLOW, PURPLE, SEA_GREEN, ORANGE, FROST)

# Calendar (dark -> light): <1h, 1-2h, 2-3h, 3-4h, 4h+
CAL_COLORS = [BLUE, FROST, SEA_GREEN, GREEN, YELLOW]
CAL_LABELS = ["< 1h", "1–2h", "2–3h", "3–4h", "4h +"]

<<<<<<< HEAD
ACTIVITIES = ["Reading", "Assessment", "Methodology"]
ACT_COLORS = {"Reading": CYAN, "Assessment": GREEN, "Methodology": PURPLE,
              "Unspecified": DISABLED}
LEGACY_PHASES = {"Enumeration", "Pre-exploit", "Post-exploit", "Lateral movement"}
DEFAULT_SECTION = "Study"
NO_SUBSECTION = "No subsection"
=======
LEGACY_PHASES = {"Enumeration", "Pre-exploit", "Post-exploit", "Lateral movement"}
DEFAULT_SECTION = "CPTS"
>>>>>>> origin/master

# (name, start hour, end hour); late night wraps past midnight (23 -> 29 = 5 AM)
TIME_BANDS = [("Morning", 5, 12), ("Afternoon", 12, 18),
              ("Evening", 18, 23), ("Late night", 23, 29)]

MODE_INFO = {  # name, color, text-on-color
    "focus":       ("Focus",       CYAN, DARK_INK),
    "short_break": ("Short break", GREEN, DARK_INK),
    "long_break":  ("Long break",  PURPLE, DARK_INK),
}

DEFAULT_SETTINGS = {
    "focus_min": 25,
    "short_break_min": 5,
    "long_break_min": 15,
    "sessions_before_long": 4,
    "auto_start_breaks": True,
    "auto_start_focus": False,
    "min_log_minutes": 1,       # partial sessions shorter than this are not logged
    "daily_goal_hours": 4,
    "streak_min_minutes": 30,   # a day counts toward the streak at this many minutes
    "cutoff_hour": 23,          # one small "it's 11 PM" notification per day
    "browser_mode": "track",    # "track" or "lock"; fixed when a focus session starts
    "lock_style": "allow",      # "allow": block all but the allow list
                                # "block": allow all but the block list
    "last_module": "",
    "last_kind": "module",      # "module" or "phase"
    "last_activity": "Reading",
    "music_enabled": True,
    "music_muted": False,
    "music_volume": 60,
    "music_file": "",           # empty = focus.mp3 next to the app
}

<<<<<<< HEAD
DEFAULT_MODULES = ["Chapter one", "Practice exercises", "Review notes"]
=======
DEFAULT_MODULES = [
    "Penetration Testing Process", "Getting Started", "Network Enumeration with Nmap",
    "Footprinting", "Information Gathering - Web Edition", "Vulnerability Assessment",
    "File Transfers", "Shells & Payloads", "Using the Metasploit Framework",
    "Password Attacks", "Attacking Common Services",
    "Pivoting, Tunneling, and Port Forwarding",
    "Active Directory Enumeration & Attacks", "Using Web Proxies",
    "Attacking Web Applications with Ffuf", "Login Brute Forcing",
    "SQL Injection Fundamentals", "SQLMap Essentials", "Cross-Site Scripting (XSS)",
    "File Inclusion", "File Upload Attacks", "Command Injections", "Web Attacks",
    "Attacking Common Applications", "Linux Privilege Escalation",
    "Windows Privilege Escalation", "Documentation & Reporting",
    "Attacking Enterprise Networks",
]
>>>>>>> origin/master

DEFAULT_ALLOWLIST = """\
# Sites allowed during a Lock-mode focus session. One per line.
#   example.com      -> exactly that host
#   *.example.com    -> example.com and every subdomain of it
# Changes apply from the NEXT focus session, never the running one.
<<<<<<< HEAD
example.com
=======
academy.hackthebox.com
*.htb-cloud.com
>>>>>>> origin/master
"""

DEFAULT_BLOCKLIST = """\
# Sites blocked during a Lock-mode focus session when using the BLOCK list.
#   example.com      -> exactly that host
#   *.example.com    -> example.com and every subdomain of it
# Changes apply from the NEXT focus session, never the running one.
<<<<<<< HEAD
*.example.org
=======
*.reddit.com
>>>>>>> origin/master
"""
def load_settings():
    DATA_DIR.mkdir(exist_ok=True)
    settings = dict(DEFAULT_SETTINGS)
    if SETTINGS_FILE.exists():
        try:
            settings.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            pass
    return settings


<<<<<<< HEAD
def save_settings(settings):
    DATA_DIR.mkdir(exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(settings, indent=2), encoding="utf-8")
=======
def save_settings(settings, path=SETTINGS_FILE):
    DATA_DIR.mkdir(exist_ok=True)
    path.write_text(json.dumps(settings, indent=2), encoding="utf-8")
>>>>>>> origin/master


def load_modules():
    """modules.txt: one module per line, '#' lines are comments. Edit freely."""
    DATA_DIR.mkdir(exist_ok=True)
    if not MODULES_FILE.exists():
        MODULES_FILE.write_text(
            "# One module per line. Order here = order in the app and charts.\n"
            + "\n".join(DEFAULT_MODULES) + "\n", encoding="utf-8")
    modules = []
    for line in MODULES_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and line not in modules:
            modules.append(line)
    return modules


def legacy_section(name):
<<<<<<< HEAD
    if name.casefold().startswith("reading "):
        return "Reading"
    if name.casefold().startswith("projects "):
        return "Projects"
=======
    if name.casefold().startswith("security+ "):
        return "Security+"
    if name.casefold().startswith("ine "):
        return "INE"
>>>>>>> origin/master
    return DEFAULT_SECTION


def load_sections():
    if SECTIONS_FILE.exists():
        data = json.loads(SECTIONS_FILE.read_text(encoding="utf-8"))
        if data.get("version") == 3:
            return data["active"], data["deleted"]
        if data.get("version") == 2:
            active, deleted = data["active"], data["deleted"]
        else:
            active, deleted = data, {}
        return ({name: {"modules": modules, "subsections": {}} for name, modules in active.items()},
                {name: {"modules": modules, "subsections": {}} for name, modules in deleted.items()})
    sections = {name: {"modules": [], "subsections": {}}
<<<<<<< HEAD
                for name in (DEFAULT_SECTION, "Projects", "Reading")}
=======
                for name in (DEFAULT_SECTION, "INE", "Security+")}
>>>>>>> origin/master
    for name in load_modules():
        sections[legacy_section(name)]["modules"].append(name)
    save_sections(sections, {})
    return sections, {}


<<<<<<< HEAD
def save_sections(active, deleted):
    tmp = SECTIONS_FILE.with_suffix(".tmp")
    data = {"version": 3, "active": active, "deleted": deleted}
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    tmp.replace(SECTIONS_FILE)
=======
def save_sections(active, deleted, path=SECTIONS_FILE):
    tmp = path.with_suffix(".tmp")
    data = {"version": 3, "active": active, "deleted": deleted}
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    tmp.replace(path)
>>>>>>> origin/master


def load_meta():
    try:
        data = json.loads(META_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    if data.get("version") == 2:
        return data["sections"]
    meta = {}
    for name, details in data.items():
        meta.setdefault(legacy_section(name), {})[name] = details
    return meta


<<<<<<< HEAD
def save_meta(meta):
    DATA_DIR.mkdir(exist_ok=True)
    tmp = META_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps({"version": 2, "sections": meta}, indent=2,
                             ensure_ascii=False), encoding="utf-8")
    tmp.replace(META_FILE)


def meta_for(meta, name):
    m = meta.setdefault(name, {})
    m.setdefault("methodology", False)
    m.setdefault("flags", [])
    return m
=======
def save_meta(meta, path=META_FILE):
    DATA_DIR.mkdir(exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"version": 2, "sections": meta}, indent=2,
                             ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def unique_name(value, existing):
    name = value.strip()
    if not name or name.casefold() in {x.casefold() for x in existing}:
        raise ValueError("Choose a unique, nonempty name.")
    return name
>>>>>>> origin/master


def migrate_log():
    """Add missing activity and section columns, keeping a backup of the old log."""
    if not LOG_FILE.exists() or LOG_FILE.stat().st_size == 0:
        return
    with LOG_FILE.open(newline="", encoding="utf-8") as f:
        header = next(csv.reader(f), None)
    if header == FIELDS:
        return
    with LOG_FILE.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    bak = LOG_FILE.with_name("sessions.csv.bak")
    if bak.exists():
        bak = LOG_FILE.with_name(f"sessions.{dt.datetime.now():%Y%m%d-%H%M%S}.csv.bak")
    shutil.copy2(LOG_FILE, bak)
    tmp = LOG_FILE.with_suffix(".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            r["section"] = r.get("section") or legacy_section(r.get("module") or "")
            w.writerow({k: (r.get(k) or "") for k in FIELDS})
    tmp.replace(LOG_FILE)


def read_log():
    if not LOG_FILE.exists():
        return []
    rows = []
    with LOG_FILE.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                r["actual_min"] = float(r["actual_min"])
                dt.date.fromisoformat(r["date"])
            except (KeyError, TypeError, ValueError):
                continue
            r["module"] = r.get("module") or "?"
            r["activity"] = r.get("activity") or "Unspecified"
            r["section"] = r.get("section") or legacy_section(r["module"])
            rows.append(r)
    return rows


_csv_lock = threading.Lock()


def append_csv(path, fields, row):
    with _csv_lock:
        DATA_DIR.mkdir(exist_ok=True)
        is_new = not path.exists() or path.stat().st_size == 0
        with path.open("a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            if is_new:
                w.writeheader()
            w.writerow(row)


def append_log(row):
    append_csv(LOG_FILE, FIELDS, row)


# ---- allowlist ----
def normalize_pattern(s):
    """Accepts 'example.com', '*.example.com' or a pasted URL."""
    s = s.strip().lower()
    if not s or s.startswith("#"):
        return ""
    wild = s.startswith("*.")
    if wild:
        s = s[2:]
    if "://" in s:
        s = urlsplit(s).hostname or ""
    s = s.split("/")[0].split(":")[0].strip(".")
    if not s:
        return ""
    return ("*." + s) if wild else s


SITE_LISTS = {"allow": (ALLOW_FILE, DEFAULT_ALLOWLIST),
              "block": (BLOCK_FILE, DEFAULT_BLOCKLIST)}


def load_sitelist(style):
    path, default = SITE_LISTS[style]
    DATA_DIR.mkdir(exist_ok=True)
    if not path.exists():
        path.write_text(default, encoding="utf-8")
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        p = normalize_pattern(line)
        if p and p not in out:
            out.append(p)
    return out


def save_sitelist(style, patterns):
    path, default = SITE_LISTS[style]
    header = [l for l in default.splitlines() if l.startswith("#")]
    path.write_text("\n".join(header + patterns) + "\n", encoding="utf-8")


def load_allowlist():
    return load_sitelist("allow")


def host_matches(host, pattern):
    host = (host or "").lower().strip(".")
    if pattern.startswith("*."):
        base = pattern[2:]
        return host == base or host.endswith("." + base)
    return host == pattern


def host_allowed(host, patterns):
    return any(host_matches(host, p) for p in patterns)


def load_server_conf():
    DATA_DIR.mkdir(exist_ok=True)
    conf = {}
    try:
        conf = json.loads(SERVER_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        pass
    if not conf.get("token") or not conf.get("port"):
        conf = {"port": conf.get("port") or 47321, "token": secrets.token_urlsafe(24)}
        SERVER_FILE.write_text(json.dumps(conf, indent=2), encoding="utf-8")
    return conf


# ----------------------------------------------------------------------------
# Formatting & analytics (pure functions, no Tk)
# ----------------------------------------------------------------------------
def fmt_minutes(m):
    m = int(round(m))
    if m < 60:
        return f"{m}m"
    return f"{m // 60}h {m % 60:02d}m"


def fmt_h(minutes):
    return f"{minutes / 60:.1f} h"


def range_days(range_name):
    return {"Today": 1, "Last 7 days": 7, "Last 30 days": 30}.get(range_name)


def filter_rows(rows, range_name):
    days = range_days(range_name)
    if days is None:
        return rows
    cutoff = (dt.date.today() - dt.timedelta(days=days - 1)).isoformat()
    return [r for r in rows if r["date"] >= cutoff]


def daily_totals(rows):
    d = defaultdict(float)
    for r in rows:
        d[r["date"]] += r["actual_min"]
    return d


def cal_band(minutes):
    """Index into CAL_COLORS, or None for an empty day."""
    if minutes <= 0:
        return None
    return min(int(minutes // 60), 4)


def streaks(daily, min_minutes, today):
    good = {dt.date.fromisoformat(k) for k, v in daily.items() if v >= min_minutes}
    if not good:
        return 0, 0
    best = run = 0
    prev = None
    for d in sorted(good):
        run = run + 1 if prev and (d - prev).days == 1 else 1
        best = max(best, run)
        prev = d
    cur = 0
    d = today if today in good else today - dt.timedelta(days=1)  # today isn't over yet
    while d in good:
        cur += 1
        d -= dt.timedelta(days=1)
    return cur, best


def weekday_averages(daily, today):
    """Average hours per Mon..Sun, from the first logged day to today."""
    if not daily:
        return [0.0] * 7
    first = dt.date.fromisoformat(min(daily))
    counts, totals = [0] * 7, [0.0] * 7
    d = first
    while d <= today:
        counts[d.weekday()] += 1
        totals[d.weekday()] += daily.get(d.isoformat(), 0)
        d += dt.timedelta(days=1)
    return [(totals[i] / counts[i] / 60) if counts[i] else 0.0 for i in range(7)]


def _row_span(r):
    """(start datetime, end datetime) of a logged session."""
    start = dt.datetime.fromisoformat(f"{r['date']}T{r['start']}")
    try:
        end = dt.datetime.fromisoformat(f"{r['date']}T{r['end']}")
        if end <= start:
            end += dt.timedelta(days=1)  # crossed midnight
    except (KeyError, ValueError):
        end = start + dt.timedelta(minutes=r["actual_min"])
    return start, end


def spread_by_hour(rows):
    """7 x 24 matrix (Mon..Sun x hour) of minutes, each session spread over
    the clock hours it actually covered."""
    m = [[0.0] * 24 for _ in range(7)]
    for r in rows:
        try:
            start, end = _row_span(r)
        except (KeyError, ValueError):
            continue
        span = (end - start).total_seconds()
        if span <= 0:
            continue
        t = start
        while t < end:
            nxt = min(end, t.replace(minute=0, second=0, microsecond=0)
                      + dt.timedelta(hours=1))
            m[t.weekday()][t.hour] += r["actual_min"] * (nxt - t).total_seconds() / span
            t = nxt
    return m


def band_of(hour):
    h = hour if hour >= 5 else hour + 24
    for name, a, b in TIME_BANDS:
        if a <= h < b:
            return name
    return "Late night"


def band_shares(matrix):
    tot = defaultdict(float)
    for wd in range(7):
        for h in range(24):
            tot[band_of(h)] += matrix[wd][h]
    s = sum(tot.values())
    return {name: (tot[name] / s if s else 0.0) for name, *_ in TIME_BANDS}


def calendar_stats(rows, year, goal_min, streak_min, today):
    daily = daily_totals(rows)
    yd = {k: v for k, v in daily.items() if k.startswith(f"{year}-")}
    total_y = sum(yd.values())
    active_y = sum(1 for v in yd.values() if v > 0)
    out = {"total_year": total_y, "active_days": active_y,
           "avg_active": total_y / active_y if active_y else 0.0,
           "goal_days": sum(1 for v in yd.values() if v >= goal_min)}
    # avg per calendar day this year, counted from your first session
    if daily:
        first = max(dt.date(year, 1, 1), dt.date.fromisoformat(min(daily)))
        last = min(today, dt.date(year, 12, 31))
        n = (last - first).days + 1
        out["avg_day"] = total_y / n if n > 0 else 0.0
    else:
        out["avg_day"] = 0.0
    out["last7"] = sum(daily.get((today - dt.timedelta(days=i)).isoformat(), 0)
                       for i in range(7)) / 7
    wk = today - dt.timedelta(days=today.weekday())
    out["this_week"] = sum(daily.get((wk + dt.timedelta(days=i)).isoformat(), 0)
                           for i in range(7))
    lw = wk - dt.timedelta(days=7)
    out["last_week"] = sum(daily.get((lw + dt.timedelta(days=i)).isoformat(), 0)
                           for i in range(7))
    out["streak"], out["best_streak"] = streaks(daily, streak_min, today)
    if daily:
        bd, bv = max(daily.items(), key=lambda kv: kv[1])
        out["best_day"], out["best_day_min"] = bd, bv
    else:
        out["best_day"], out["best_day_min"] = None, 0.0
    shares = band_shares(spread_by_hour(rows))
    peak = max(shares.items(), key=lambda kv: kv[1]) if rows else ("—", 0)
    out["peak_band"], out["peak_share"] = peak
    out["weekday_avg"] = weekday_averages(daily, today)
    return out


def read_csv_rows(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def browsing_stats(visits, events, allow):
    """Summaries of the Edge extension's logs (visits already range-filtered)."""
    per_host = defaultdict(float)
    sessions = defaultdict(list)
    for v in visits:
        try:
            secs = float(v["secs"])
        except (KeyError, ValueError):
            continue
        per_host[v["host"]] += secs
        sessions[v.get("session_id", "")].append((v.get("date", "") + "T" + v.get("time", ""),
                                                  v["host"], secs))
    total = sum(per_host.values())
    on = sum(s for h, s in per_host.items() if host_allowed(h, allow))
    switches, first_off = [], []
    for sid, rows in sessions.items():
        rows.sort()
        hosts = [h for _, h, _ in rows]
        switches.append(sum(1 for a, b in zip(hosts, hosts[1:]) if a != b))
        try:
            start = dt.datetime.fromisoformat(sid)
        except ValueError:
            continue
        for stamp, h, secs in rows:
            if not host_allowed(h, allow):
                t = dt.datetime.fromisoformat(stamp) - dt.timedelta(seconds=secs)
                first_off.append(max(0.0, (t - start).total_seconds() / 60))
                break
    first_off.sort()
    return {
        "per_host": per_host, "total": total, "on_share": on / total if total else 0.0,
        "sessions": len(sessions),
        "switches": sum(switches) / len(switches) if switches else 0.0,
        "first_off": first_off[len(first_off) // 2] if first_off else None,
        "sessions_off": len(first_off),
        "blocked": sum(1 for e in events if e.get("type") == "blocked"),
        "unlocks": sorted((e for e in events if e.get("type") == "unlock"),
                          key=lambda e: (e.get("date", ""), e.get("time", ""))),
    }

class MusicPlayer:
    """Loops one track. Pausing keeps the position; a new app launch starts at 0."""

    def __init__(self):
        self.available = False
        self.error = ""
        self.path = None
        self.started = False
        self.playing = False
        try:
            import pygame
            pygame.mixer.init()
            self.mixer = pygame.mixer
            self.available = True
        except ImportError:
            self.error = "Music needs pygame:  pip install pygame"
        except Exception as e:  # no audio device etc.
            self.error = f"Audio unavailable: {e}"

    def load(self, path):
        if not self.available:
            return False
        self.stop()
        try:
            self.mixer.music.load(str(path))
        except Exception as e:
            self.path = None
            self.error = f"Can't play {Path(path).name}: {e}"
            return False
        self.path = Path(path)
        self.error = ""
        return True

    def unload(self):
        self.stop()
        self.path = None

    def play(self):
        if not self.available or self.path is None or self.playing:
            return
        if self.started:
            self.mixer.music.unpause()
        else:
            self.mixer.music.play(loops=-1)
            self.started = True
        self.playing = True

    def pause(self):
        if self.playing:
            self.mixer.music.pause()
            self.playing = False

    def stop(self):
        if self.available:
            self.mixer.music.stop()
        self.started = self.playing = False

    def set_volume(self, v):  # 0.0 .. 1.0
        if self.available:
            self.mixer.music.set_volume(v)

    def shutdown(self):
        if self.available:
            self.stop()
            self.mixer.quit()

class Bridge:
    UNLOCK_SECS = 5 * 60

    def __init__(self, conf):
        self.port = int(conf["port"])
        self.token = conf["token"]
        self.lock = threading.Lock()
        self.state = {"running": False}
        self.sid = None
        self.session_allow = set()   # hosts auto-allowed this session (one hop)
        self.unlocks = {}            # host -> unlock-until (epoch secs)
        self.last_seen = 0.0
        self.error = ""
        self.server = None

    # -- lifecycle --
    def start(self):
        bridge = self

        class Handler(_BridgeHandler):
            pass
        Handler.bridge = bridge
        try:
            self.server = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
            self.server.daemon_threads = True
        except OSError as e:
            self.error = f"port {self.port} unavailable ({e.strerror or e})"
            return
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.5},
                         daemon=True).start()

    def stop(self):
        if self.server:
            threading.Thread(target=self.server.shutdown, daemon=True).start()

    # -- Timer thread --
    def publish(self, state):
        with self.lock:
            if state.get("session_id") != self.sid:
                self.sid = state.get("session_id")
                self.session_allow.clear()
                self.unlocks.clear()
            self.state = state

    # -- server thread --
    def snapshot(self):
        with self.lock:
            now = time.time()
            self.unlocks = {h: u for h, u in self.unlocks.items() if u > now}
            out = dict(self.state)
            out["session_allow"] = sorted(self.session_allow)
            out["unlocks"] = [{"host": h, "until": u} for h, u in self.unlocks.items()]
            out["now"] = now
            return out

    def _focus_active(self, st):
        return st.get("running") and st.get("phase") == "focus"

    def _row(self, st, **extra):
        now = dt.datetime.now()
        row = {"date": now.date().isoformat(), "time": now.strftime("%H:%M:%S"),
               "session_id": st.get("session_id", ""), "module": st.get("module", ""),
               "activity": st.get("activity", "")}
        row.update(extra)
        return row

    def visit(self, host, secs):
        st = self.snapshot()
        if not self._focus_active(st) or st.get("paused"):
            return {"ok": True, "logged": False}
        secs = max(0, min(3600, int(secs)))
        if host and secs:
            append_csv(BROWSE_LOG, BROWSE_FIELDS, self._row(st, host=host, secs=secs))
        return {"ok": True, "logged": True}

    def event(self, kind, host, detail=""):
        st = self.snapshot()
        if kind not in ("blocked", "switch") or not self._focus_active(st):
            return {"ok": True, "logged": False}
        append_csv(EVENTS_LOG, EVENT_FIELDS,
                   self._row(st, type=kind, host=host, detail=str(detail)[:300]))
        return {"ok": True, "logged": True}

    def unlock(self, host, reason):
        st = self.snapshot()
        reason = (reason or "").strip()
        if not self._focus_active(st) or st.get("browser_mode") != "lock":
            return {"ok": False, "error": "no locked session running"}
        if len(reason) < 3:
            return {"ok": False, "error": "give yourself a reason"}
        if not host:
            return {"ok": False, "error": "no site"}
        until = time.time() + self.UNLOCK_SECS
        with self.lock:
            self.unlocks[host] = until
        append_csv(EVENTS_LOG, EVENT_FIELDS,
                   self._row(st, type="unlock", host=host, detail=reason[:300]))
        return {"ok": True, "until": until}

    def allow_child(self, host, opener):
        """A tab opened BY an allowlisted site is allowed for this session.
        Only one hop: the opener must be on the real allowlist."""
        st = self.snapshot()
        if not self._focus_active(st) or st.get("browser_mode") != "lock" \
                or st.get("lock_style", "allow") != "allow":
            return {"ok": False}
        if not host or not host_allowed(opener, st.get("allow", [])):
            return {"ok": False, "error": "opener not allowlisted"}
        if host_allowed(host, st.get("allow", [])):
            return {"ok": True}
        with self.lock:
            new = host not in self.session_allow
            self.session_allow.add(host)
        if new:
            append_csv(EVENTS_LOG, EVENT_FIELDS,
                       self._row(st, type="auto_allow", host=host,
                                 detail=f"opened from {opener}"))
        return {"ok": True}


class _BridgeHandler(BaseHTTPRequestHandler):
    bridge = None
    server_version = "Pomodoro"
    sys_version = ""

    def log_message(self, *args):  # pythonw has no stderr; stay silent
        pass

    EXT_SCHEMES = ("chrome-extension://", "extension://")

    def _ext_origin(self):
        o = self.headers.get("Origin", "")
        return o if o.startswith(self.EXT_SCHEMES) else ""

    def _send(self, code, obj=None):
        body = json.dumps(obj if obj is not None else {}).encode()
        self.send_response(code)
        if self._ext_origin():
            self.send_header("Access-Control-Allow-Origin", self._ext_origin())
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self):
        b = self.bridge
        # DNS-rebinding guard: only our own host names
        if self.headers.get("Host", "") not in (f"127.0.0.1:{b.port}",
                                                f"localhost:{b.port}"):
            return False
        # web pages carry an http(s) Origin; the extension carries its own scheme
        origin = self.headers.get("Origin", "")
        if origin and not origin.startswith(self.EXT_SCHEMES):
            return False
        return secrets.compare_digest(self.headers.get("X-Pomo-Token", ""), b.token)

    def do_OPTIONS(self):
        """Preflights are answered only for the extension; web pages get 403,
        so they can never send the token header."""
        origin = self._ext_origin()
        if not origin:
            self.send_response(403)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Methods", "GET, POST")
        self.send_header("Access-Control-Allow-Headers", "X-Pomo-Token, Content-Type")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        if not self._authorized():
            return self._send(401, {"error": "unauthorized"})
        if self.path.split("?")[0] == "/state":
            self.bridge.last_seen = time.time()
            return self._send(200, self.bridge.snapshot())
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._authorized():
            return self._send(401, {"error": "unauthorized"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n > 16384:
                return self._send(413, {"error": "too large"})
            data = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(data, dict):
                raise ValueError
        except (ValueError, json.JSONDecodeError):
            return self._send(400, {"error": "bad json"})
        b = self.bridge
        b.last_seen = time.time()
        host = str(data.get("host", "")).lower()[:253]
        path = self.path.split("?")[0]
        if path == "/visit":
            return self._send(200, b.visit(host, data.get("secs", 0)))
        if path == "/event":
            return self._send(200, b.event(str(data.get("type", "")), host,
                                           data.get("detail", "")))
        if path == "/unlock":
            return self._send(200, b.unlock(host, str(data.get("reason", ""))))
        if path == "/allow-child":
            return self._send(200, b.allow_child(
                host, str(data.get("opener", "")).lower()[:253]))
        self._send(404, {"error": "not found"})


# ----------------------------------------------------------------------------
# Main app
class PomodoroApp:
    def __init__(self):
        DATA_DIR.mkdir(exist_ok=True)
        migrate_log()
        self.settings = load_settings()
<<<<<<< HEAD
=======
        self.activities = self.settings.setdefault("activities", ["Reading"])
>>>>>>> origin/master
        self.sections, self.deleted_sections = load_sections()
        self.section_meta = load_meta()
        self.selections = self.settings.setdefault("section_selections", {})
        legacy_module = self.settings.get("last_module") or ""
        previous = self.settings.get("last_section") or legacy_section(legacy_module)
        self.current_section = previous if previous in self.sections else next(iter(self.sections))
        if "last_section" not in self.settings:
            self.selections.setdefault(self.current_section, {
                "module": legacy_module,
                "kind": self.settings["last_kind"],
                "activity": self.settings["last_activity"],
            })
        self.restore_selection()

        # timer state
        self.mode = "focus"
        self.running = False
        self.paused = False
        self.end_at = 0.0
        self.remaining = self.mode_seconds()
        self.phase_duration = self.remaining
        self.active_secs = 0.0
        self.resumed_at = 0.0
        self.session_start = None
        self.session_id = None
        self.session_section = None
        self.session_subsection = None
        self.session_module = None
        self.session_activity = None
        self.session_planned = 0
        self.session_browser_mode = self.settings["browser_mode"]
        self.session_allowlist = []
        self.session_blocklist = []
        self.session_lock_style = self.settings.get("lock_style", "allow")
        self.cycle_count = 0
        self._cutoff_day = None
        self._populating = False
        self._windows = {}
        self.music_status = ""

        self.bridge = Bridge(load_server_conf())
        self.bridge.start()
        self.music = MusicPlayer()
        self.rows = []
    @property
    def modules(self):
        return self.main_modules + [name for names in self.subsections.values() for name in names]

    @property
    def main_modules(self):
        return self.sections[self.current_section]["modules"]

    @property
    def subsections(self):
        return self.sections[self.current_section]["subsections"]

    @property
    def meta(self):
        return self.section_meta.setdefault(self.current_section, {})

    def restore_selection(self):
        selection = self.selections.get(self.current_section, {})
        self.current_module = "" if selection.get("kind") == "phase" else selection.get("module", "")

    def saved_activity(self):
        activity = self.selections.get(self.current_section, {}).get("activity")
<<<<<<< HEAD
        return activity if activity in ACTIVITIES else "Reading"
=======
        return activity if activity in self.activities else "Reading"
>>>>>>> origin/master

    def remember_selection(self):
        self.settings["last_section"] = self.current_section
        self.selections[self.current_section] = {
            "module": self.current_module,
            "activity": self.activity,
        }
        save_settings(self.settings)

    def music_path(self):
        return Path(self.settings.get("music_file") or DEFAULT_MUSIC)

    def load_music_file(self):
        p = self.music_path()
        if not self.music.available:
            self.music_status = self.music.error
        elif not p.exists():
            self.music.unload()
            self.music_status = f"{p.name} not found — put it next to the app or Choose…"
        elif self.music.load(p):
            self.music_status = f"♪  {p.name}"
        else:
            self.music_status = self.music.error
        self.apply_volume()
        self.sync_music()

    def apply_volume(self, muted=None, volume=None):
        muted = self.settings["music_muted"] if muted is None else muted
        volume = self.settings["music_volume"] if volume is None else volume
        self.music.set_volume(0.0 if muted else volume / 100)

    def sync_music(self):
        """Play only while a focus session is actively running."""
        should_play = (self.settings["music_enabled"] and self.running
                       and not self.paused and self.mode == "focus")
        if should_play:
            self.music.play()
        else:
            self.music.pause()

    def mode_seconds(self, mode=None):
        key = {"focus": "focus_min", "short_break": "short_break_min",
               "long_break": "long_break_min"}[mode or self.mode]
        return self.settings[key] * 60

    def start_pause(self):
        if not self.running:
            self.start()
        elif self.paused:
            self.resume()
        else:
            self.pause()

    def start(self):
        if self.mode == "focus":
            if not self.current_module:
                return
            self.session_section = self.current_section
            self.session_module = self.current_module
            self.session_subsection = self.subsection_for(self.current_module)
            self.session_activity = self.activity
            self.session_start = dt.datetime.now()
            self.session_id = self.session_start.strftime("%Y-%m-%dT%H:%M:%S")
            self.session_planned = self.settings["focus_min"]
            self.session_browser_mode = self.settings["browser_mode"]
            self.session_lock_style = self.settings.get("lock_style", "allow")
            self.session_allowlist = load_sitelist("allow")
            self.session_blocklist = load_sitelist("block")
            self.active_secs = 0.0
        self.remaining = self.mode_seconds()
        self.running = True
        self.phase_duration = self.remaining
        self.paused = False
        self.resumed_at = time.monotonic()
        self.end_at = self.resumed_at + self.remaining
        self.update_display()

    def pause(self):
        now = time.monotonic()
        self.remaining = max(0.0, self.end_at - now)
        self.active_secs += now - self.resumed_at
        self.paused = True
        self.update_display()

    def resume(self):
        self.resumed_at = time.monotonic()
        self.end_at = self.resumed_at + self.remaining
        self.paused = False
        self.update_display()

    def elapsed_secs(self):
        extra = 0.0
        if self.running and not self.paused:
            extra = time.monotonic() - self.resumed_at
        return self.active_secs + extra

    def finish_phase(self):
        if self.mode == "focus":
            self.log_session(completed=True)
            self.cycle_count += 1
            n = self.settings["sessions_before_long"]
            nxt = "long_break" if self.cycle_count % n == 0 else "short_break"
            auto = self.settings["auto_start_breaks"]
            msg = (f"Logged {self.session_planned} min of {self.session_activity} · "
                   f"{self.session_module}.")
        else:
            nxt = "focus"
            auto = self.settings["auto_start_focus"]
            msg = "Break over. Back to work."
        send(phaseEnded=self.mode, message=msg)
        self.set_mode(nxt)
        if auto:
            self.start()

    def set_mode(self, mode):
        self.mode = mode
        self.running = False
        self.paused = False
        self.active_secs = 0.0
        self.session_id = None  # any phase change ends the focus session
        self.remaining = self.mode_seconds()
        self.update_display()

    def stop(self):
        if not self.running:
            return
        if self.mode == "focus":
            mins = self.elapsed_secs() / 60
            if self.log_session(completed=False):
                msg = f"Stopped early. Logged {fmt_minutes(mins)} of {self.session_module}."
            else:
                msg = "Stopped. Under the minimum, not logged."
            self.notify(msg)
        self.set_mode("focus")

    def skip_break(self):
        if self.mode != "focus":
            self.set_mode("focus")
            if self.settings["auto_start_focus"]:
                self.start()

    def log_session(self, completed):
        elapsed = self.elapsed_secs()
        minutes = round(elapsed / 60, 2)
        if completed:
            minutes = float(self.session_planned)
        elif minutes < self.settings["min_log_minutes"]:
            return False
        now = dt.datetime.now()
        append_log({
            "date": self.session_start.date().isoformat(),
            "start": self.session_start.strftime("%H:%M:%S"),
            "end": now.strftime("%H:%M:%S"),
            "module": self.session_module,
            "planned_min": self.session_planned,
            "actual_min": minutes,
            "completed": "yes" if completed else "no",
            "activity": self.session_activity,
            "section": self.session_section,
        })
        self.rows = read_log()
        return True
    def publish_bridge(self):
        focus_running = self.running and self.mode == "focus"
        self.bridge.publish({
            "app": "pomodoro",
            "running": bool(self.running),
            "phase": self.mode,
            "paused": bool(self.paused),
            "session_id": self.session_id if focus_running else None,
            "browser_mode": self.session_browser_mode if focus_running else None,
            "remaining": int(self.remaining),
            "module": self.session_module if focus_running else None,
            "activity": self.session_activity if focus_running else None,
            "lock_style": self.session_lock_style if focus_running else None,
            "allow": list(self.session_allowlist)
            if focus_running and self.session_lock_style == "allow" else [],
            "block": list(self.session_blocklist)
            if focus_running and self.session_lock_style == "block" else [],
        })

    def subsection_for(self, module):
        return next((k for k,v in self.subsections.items() if module in v), None)

    def update_display(self):
        self.sync_music()
        self.publish_bridge()

    def notify(self, msg):
        send(notice=msg)

    def tick(self):
        if self.running and not self.paused:
            self.remaining = max(0, self.end_at - time.monotonic())
            if not self.remaining:
                self.finish_phase()
        now = dt.datetime.now()
        if now.hour == self.settings["cutoff_hour"] and self._cutoff_day != now.date():
            self._cutoff_day = now.date()
            self.notify("You've reached your study cutoff for today.")
        self.update_display()

    def select(self, section, module=None, activity=None):
        if section not in self.sections:
            raise ValueError("Unknown section")
<<<<<<< HEAD
=======
        if activity is not None and activity not in self.activities:
            raise ValueError("Unknown activity")
>>>>>>> origin/master
        self.current_section = section
        self.restore_selection()
        if module is not None:
            self.current_module = module
        if self.current_module not in self.modules:
            self.current_module = next(iter(self.modules), "")
        self.activity = activity or self.saved_activity()
        self.remember_selection()

<<<<<<< HEAD
=======
    def rename_section(self, old, new):
        if old not in self.sections:
            raise ValueError("Unknown section")
        new = unique_name(new, (key for key in [*self.sections, *self.deleted_sections] if key != old))
        if old == new:
            return

        def renamed(mapping):
            return {new if k == old else k: v for k, v in mapping.items()}

        sections = renamed(self.sections)
        meta = renamed(self.section_meta)
        current = new if old == self.current_section else self.current_section
        settings = dict(self.settings, last_section=current,
                        section_selections=renamed(self.selections))
        # Prepare all replacements before changing the live files. A locked CSV
        # must not leave settings or review flags pointing at a different name.
        with tempfile.TemporaryDirectory(dir=DATA_DIR) as folder:
            stage = Path(folder)
            save_sections(sections, self.deleted_sections, stage / SECTIONS_FILE.name)
            save_meta(meta, stage / META_FILE.name)
            save_settings(settings, stage / SETTINGS_FILE.name)
            paths = [SECTIONS_FILE, META_FILE, SETTINGS_FILE]
            if LOG_FILE.exists() and LOG_FILE.stat().st_size:
                with LOG_FILE.open(newline="", encoding="utf-8") as src, \
                     (stage / LOG_FILE.name).open("w", newline="", encoding="utf-8") as dst:
                    reader, writer = csv.reader(src), csv.writer(dst)
                    header = next(reader)
                    index = header.index("section")
                    writer.writerow(header)
                    changed = False
                    for row in reader:
                        if len(row) > index and row[index] == old:
                            row[index] = new
                            changed = True
                        writer.writerow(row)
                if changed:
                    paths.insert(0, LOG_FILE)
            replaced = []
            try:
                for path in paths:
                    backup = stage / (path.name + ".bak")
                    if path.exists():
                        shutil.copy2(path, backup)
                    (stage / path.name).replace(path)
                    replaced.append((path, backup))
            except OSError:
                for path, backup in reversed(replaced):
                    if backup.exists():
                        backup.replace(path)
                    else:
                        path.unlink()
                raise
        self.sections, self.section_meta, self.settings = sections, meta, settings
        self.selections = settings["section_selections"]
        self.current_section = current
        if self.session_section == old:
            self.session_section = new
        for row in self.rows:
            if row["section"] == old:
                row["section"] = new

>>>>>>> origin/master
    def dispatch(self, action, value=None):
        s = self.settings
        section = self.current_section
        if action == "select":
            self.select(*value)
        elif action == "toggle":
            if not self.running and self.mode == "focus" and not self.current_module:
                raise ValueError("Choose a module first.")
            self.start_pause()
        elif action == "stop":
            self.stop()
        elif action == "skip":
            self.skip_break()
<<<<<<< HEAD
        elif action in ("section", "restore", "archive", "group", "ungroup", "module", "move"):
            name = value.strip()
            if action in ("section", "group", "module"):
                existing = {"section":[*self.sections, *self.deleted_sections],
                            "group":[*self.subsections, NO_SUBSECTION], "module":self.modules}[action]
                if not name or name.casefold() in {x.casefold() for x in existing}:
                    raise ValueError("Choose a unique, nonempty name.")
            if action == "section":
                self.sections[name] = {"modules":[], "subsections":{}}
                section = name
            elif action == "archive":
                if len(self.sections) == 1 or (self.running and section == self.session_section):
                    raise ValueError("Keep one active section and finish the current session first.")
                self.deleted_sections[section] = self.sections.pop(section)
                section = next(iter(self.sections))
            elif action == "restore":
                self.sections[name] = self.deleted_sections.pop(name)
                section = name
            elif action == "group":
                self.subsections[name] = []
            elif action == "ungroup":
                self.main_modules.extend(self.subsections.pop(name))
            elif action == "module":
                self.main_modules.append(name)
            elif action == "move":
                dest = self.subsections[name] if name else self.main_modules
                for group in [self.main_modules, *self.subsections.values()]:
                    if self.current_module in group:
                        group.remove(self.current_module)
                        dest.append(self.current_module)
                        break
            save_sections(self.sections, self.deleted_sections)
            self.select(section, name if action == "module" else None)
        elif action in ("flag", "done", "method"):
            if action == "done":
                sec, mod, idx = value
                self.section_meta[sec][mod]["flags"].pop(idx)
            elif self.current_module:
                info = meta_for(self.meta, self.current_module)
                if action == "method":
                    info["methodology"] = not info["methodology"]
                elif value.strip():
                    info["flags"].append(value.strip())
=======
        elif action == "rename":
            self.rename_section(*value)
        elif action == "addActivity":
            name = unique_name(value, self.activities)
            self.activities.append(name)
            self.select(section, self.current_module, name)
        elif action in ("section", "restore", "archive", "group", "ungroup", "module", "move"):
            selected = None
            if action == "section":
                name = unique_name(value, [*self.sections, *self.deleted_sections])
                self.sections[name] = {"modules":[], "subsections":{}}
                section = name
            elif action == "archive":
                target = value or section
                if len(self.sections) == 1 or (self.running and self.mode == "focus" and target == self.session_section):
                    raise ValueError("Keep one active section and finish the current session first.")
                self.deleted_sections[target] = self.sections.pop(target)
                if section == target:
                    section = next(iter(self.sections))
            elif action == "restore":
                self.sections[value] = self.deleted_sections.pop(value)
                section = value
            elif action == "group":
                name = unique_name(value, [*self.subsections, "Ungrouped"])
                self.subsections[name] = []
            elif action == "ungroup":
                self.main_modules.extend(self.subsections.pop(value))
            elif action == "module":
                group, name = value if isinstance(value, list) else ("", value)
                selected = unique_name(name, self.modules)
                dest = self.subsections[group] if group else self.main_modules
                dest.append(selected)
            elif action == "move":
                source, module, name = value if isinstance(value, list) else (section, self.current_module, value)
                if source != section:
                    raise ValueError("Section changed. Drag the module again.")
                if module not in self.modules or (name and name not in self.subsections):
                    raise ValueError("Unknown module or submodule.")
                dest = self.subsections[name] if name else self.main_modules
                if module not in dest:
                    self.subsections.get(self.subsection_for(module), self.main_modules).remove(module)
                    dest.append(module)
            save_sections(self.sections, self.deleted_sections)
            self.select(section, selected)
        elif action in ("flag", "done"):
            if action == "done":
                sec, mod, idx = value
                self.section_meta[sec][mod]["flags"].pop(idx)
            elif self.current_module and value.strip():
                info = self.meta.setdefault(self.current_module, {})
                info.setdefault("flags", []).append(value.strip())
>>>>>>> origin/master
            save_meta(self.section_meta)
        elif action == "settings":
            for key in ("allow","block"):
                if key in value:
                    save_sitelist(key, list(dict.fromkeys(filter(None, map(normalize_pattern, value.pop(key).splitlines())))))
            s.update(value)
            save_settings(s)
            if not self.running:
                self.remaining = self.phase_duration = self.mode_seconds()
            if "music_file" in value:
                self.load_music_file()
            self.apply_volume()
        elif action == "report":
            rows = filter_rows(self.rows, value)
            browser = browsing_stats(filter_rows(read_csv_rows(BROWSE_LOG), value),
                                     filter_rows(read_csv_rows(EVENTS_LOG), value), load_allowlist())
            send(report=dict(hours=spread_by_hour(rows), browser=browser, rows=rows))
            return
        self.update_display()
        self.snapshot()

    def snapshot(self):
        s = self.settings
        today = dt.date.today()
        stats = calendar_stats(self.rows, today.year, s["daily_goal_hours"]*60, s["streak_min_minutes"], today)
        send(data=dict(settings=s, sections=self.sections, deleted=list(self.deleted_sections),
                       meta=self.section_meta, section=self.current_section, module=self.current_module,
                       activity=self.activity, rows=self.rows, stats=stats, music=self.music_status,
                       port=self.bridge.port, error=self.bridge.error, allow=load_sitelist("allow"),
                       block=load_sitelist("block")), timer=self.timer())

    def timer(self):
        return dict(mode=self.mode, running=self.running, paused=self.paused,
                    remaining=math.ceil(self.remaining), duration=self.phase_duration,
                    cycle=self.cycle_count, module=self.session_module, activity=self.session_activity,
                    section=self.session_section, connected=time.time()-self.bridge.last_seen < 15)


def send(**fields):
    print(json.dumps(fields, ensure_ascii=True, allow_nan=False), flush=True)


def main():
    app = PomodoroApp()
    app.rows = read_log()
    app.select(app.current_section)
    app.load_music_file()
    commands = queue.Queue()

    def listen():
        for line in sys.stdin:
            commands.put(json.loads(line))
        commands.put(["quit"])

    threading.Thread(target=listen, daemon=True).start()
    app.snapshot()
    previous = None
    day = dt.date.today()
    while True:
        try:
            mode = app.mode
            app.tick()
            if mode != app.mode or day != dt.date.today():
                day = dt.date.today()
                app.snapshot()
            current = app.timer()
            if previous != current:
                send(timer=current)
                previous = current
            cmd = commands.get(timeout=.2)
            if cmd[0] == "quit":
                if len(cmd)>1 and cmd[1]:
                    app.stop()
                break
            app.dispatch(*cmd)
        except queue.Empty:
            continue
        except Exception as exc:
            app.running = False if app.remaining <= 0 else app.running
            send(error=str(exc))
    app.music.shutdown()
    app.bridge.stop()


if __name__ == "__main__":
    main()
