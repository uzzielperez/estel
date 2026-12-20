"""Content registry: apps, workshops and talks stored as TOML files in content/."""
from __future__ import annotations

import datetime as dt
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"

KINDS = {
    "app": "apps",
    "workshop": "workshops",
    "talk": "talks",
}

STATUSES = {
    "app": ["idea", "building", "live", "paused"],
    "workshop": ["planned", "confirmed", "done", "cancelled"],
    "talk": ["planned", "confirmed", "done", "cancelled"],
}

AREAS = ["health", "community", "climate", "local", "learning"]

# Field order used when writing files. Anything else is kept, appended at the end.
FIELDS = {
    "app": ["title", "tagline", "area", "status", "summary", "url", "repo",
            "started", "tags", "draft", "body"],
    "workshop": ["title", "status", "date", "time", "duration", "location", "format",
                 "audience", "summary", "register", "materials", "apps", "tags",
                 "draft", "body"],
    "talk": ["title", "status", "date", "event", "location", "summary", "slides",
             "video", "apps", "tags", "draft", "body"],
}

TEMPLATES = {
    "app": {"tagline": "", "area": "community", "status": "idea", "summary": "",
            "url": "", "repo": "", "started": "", "tags": [], "draft": True, "body": ""},
    "workshop": {"status": "planned", "date": "", "time": "", "duration": "2h",
                 "location": "", "format": "in-person", "audience": "", "summary": "",
                 "register": "", "materials": "", "apps": [], "tags": [], "draft": True,
                 "body": ""},
    "talk": {"status": "planned", "date": "", "event": "", "location": "", "summary": "",
             "slides": "", "video": "", "apps": [], "tags": [], "draft": True, "body": ""},
}


@dataclass
class Entry:
    kind: str
    slug: str
    path: Path
    data: dict = field(default_factory=dict)

    def __getitem__(self, key):
        return self.data.get(key, "")

    @property
    def date(self) -> dt.date | None:
        raw = self.data.get("date")
        if isinstance(raw, dt.date):
            return raw
        if isinstance(raw, str) and raw:
            try:
                return dt.date.fromisoformat(raw)
            except ValueError:
                return None
        return None

    @property
    def draft(self) -> bool:
        return bool(self.data.get("draft", False))

    @property
    def ref(self) -> str:
        return f"{self.kind}/{self.slug}"


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "untitled"


def load(kind: str) -> list[Entry]:
    folder = CONTENT / KINDS[kind]
    out = []
    for p in sorted(folder.glob("*.toml")):
        with p.open("rb") as f:
            out.append(Entry(kind, p.stem, p, tomllib.load(f)))
    return out


def load_all() -> dict[str, list[Entry]]:
    return {k: load(k) for k in KINDS}


def load_site() -> dict:
    with (CONTENT / "site.toml").open("rb") as f:
        return tomllib.load(f)


def find(ref: str) -> Entry:
    if "/" not in ref:
        raise SystemExit(f"use kind/slug, e.g. app/{ref}")
    kind, slug = ref.split("/", 1)
    if kind not in KINDS:
        raise SystemExit(f"unknown kind {kind!r}; use one of {', '.join(KINDS)}")
    for e in load(kind):
        if e.slug == slug:
            return e
    raise SystemExit(f"no {kind} called {slug!r}")


# --- minimal TOML writer (flat tables: str, bool, int, date, list[str]) -------

def _fmt(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, dt.date):
        return v.isoformat()
    if isinstance(v, list):
        return "[" + ", ".join(_fmt(x) for x in v) + "]"
    s = str(v)
    if "\n" in s:
        return '"""\n' + s.replace("\\", "\\\\").replace('"""', '\\"""') + '\n"""'
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def dump(kind: str, data: dict) -> str:
    order = FIELDS[kind] + [k for k in data if k not in FIELDS[kind]]
    lines = [f"{k} = {_fmt(data[k])}" for k in order if k in data]
    return "\n".join(lines) + "\n"


def save(entry: Entry) -> None:
    entry.path.write_text(dump(entry.kind, entry.data))


def create(kind: str, title: str, **fields) -> Entry:
    slug = slugify(title)
    path = CONTENT / KINDS[kind] / f"{slug}.toml"
    if path.exists():
        raise SystemExit(f"{path.relative_to(ROOT)} already exists")
    data = {"title": title, **TEMPLATES[kind], **{k: v for k, v in fields.items() if v}}
    e = Entry(kind, slug, path, data)
    save(e)
    return e


def coerce(value: str, current):
    """Turn a CLI string into the type the field already has."""
    if isinstance(current, bool) or value.lower() in ("true", "false"):
        return value.lower() == "true"
    if isinstance(current, list):
        return [x.strip() for x in value.split(",") if x.strip()]
    return value


# --- validation --------------------------------------------------------------

def check(entries: dict[str, list[Entry]] | None = None) -> list[str]:
    entries = entries or load_all()
    problems = []
    app_slugs = {e.slug for e in entries["app"]}
    for kind, items in entries.items():
        for e in items:
            where = f"{e.path.relative_to(ROOT)}"
            if not e["title"]:
                problems.append(f"{where}: missing title")
            st = e["status"]
            if st not in STATUSES[kind]:
                problems.append(f"{where}: status {st!r} not in {STATUSES[kind]}")
            if kind == "app" and e["area"] not in AREAS:
                problems.append(f"{where}: area {e['area']!r} not in {AREAS}")
            if kind != "app":
                if e["date"] and e.date is None:
                    problems.append(f"{where}: date {e['date']!r} is not YYYY-MM-DD")
                if st == "confirmed" and not e.date:
                    problems.append(f"{where}: confirmed but has no date")
                for a in e.data.get("apps", []):
                    if a not in app_slugs:
                        problems.append(f"{where}: links unknown app {a!r}")
            if not e.draft and not e["summary"]:
                problems.append(f"{where}: published but has no summary")
    return problems
