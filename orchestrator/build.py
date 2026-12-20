"""Static site generator: content/ + site/ -> dist/."""
from __future__ import annotations

import datetime as dt
import json
import shutil
from html import escape as esc
from pathlib import Path

from .content import KINDS, ROOT, Entry, load_all, load_site

SITE = ROOT / "site"
DIST = ROOT / "dist"

AREA_LABEL = {
    "health": "Health", "community": "Community", "climate": "Climate",
    "local": "Local", "learning": "Learning",
    "science": "Science", "sport": "Sport",
}


def _paras(text: str) -> str:
    blocks = [b.strip() for b in (text or "").split("\n\n") if b.strip()]
    return "\n".join(f"<p>{esc(b)}</p>" for b in blocks)


def _date(e: Entry) -> str:
    return e.date.strftime("%-d %b %Y") if e.date else "Date to be announced"


def _link(href: str, label: str) -> str:
    return f'<a href="{esc(href)}" rel="noopener">{esc(label)}</a>' if href else ""


def _page(site: dict, title: str, body: str, depth: int = 0, desc: str = "") -> str:
    up = "../" * depth
    full = f"{title} · {site['name']}" if title else f"{site['name']} — {site['tagline']}"
    year = dt.date.today().year
    parent = site.get("parent", {})
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full)}</title>
<meta name="description" content="{esc(desc or site['description'])}">
<link rel="icon" href="{up}assets/star.svg" type="image/svg+xml">
<link rel="stylesheet" href="{up}assets/style.css">
</head>
<body>
<header class="top">
  <a class="mark" href="{up}index.html"><img src="{up}assets/star.svg" alt="" width="22" height="22"> {esc(site['name'])}</a>
  <nav>
    <a href="{up}index.html#apps">Apps</a>
    <a href="{up}index.html#events">Workshops &amp; talks</a>
    <a href="{up}index.html#amantir">Amantir</a>
  </nav>
</header>
<main>
{body}
</main>
<footer class="foot">
  <p>{esc(site['name'])} is a lab of {_link(parent.get('url', ''), parent.get('name', '')) or esc(parent.get('name', ''))}. {esc(parent.get('line', ''))}</p>
  <p class="small">© {year} · <a href="{up}registry.json">registry.json</a> · <a href="{up}llms.txt">llms.txt</a></p>
</footer>
</body>
</html>
"""


def _app_card(e: Entry, up: str = "") -> str:
    area = e["area"]
    return f"""<a class="card area-{esc(area)}" href="{up}apps/{e.slug}/">
  <span class="chip">{esc(AREA_LABEL.get(area, area))}</span>
  <span class="status s-{esc(e['status'])}">{esc(e['status'])}</span>
  <h3>{esc(e['title'])}</h3>
  <p>{esc(e['tagline'] or e['summary'])}</p>
</a>"""


def _event_row(e: Entry, up: str = "") -> str:
    kind = "Workshop" if e.kind == "workshop" else "Talk"
    where = e["event"] if e.kind == "talk" else e["format"]
    meta = " · ".join(x for x in [esc(where), esc(e["location"])] if x)
    return f"""<li class="event">
  <time>{esc(_date(e))}</time>
  <div><span class="kind">{kind}</span> <a href="{up}{KINDS[e.kind]}/{e.slug}/">{esc(e['title'])}</a>
  <div class="meta">{meta}</div></div>
</li>"""


def build(drafts: bool = False) -> Path:
    site = load_site()
    data = load_all()
    if not drafts:
        data = {k: [e for e in v if not e.draft] for k, v in data.items()}

    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(SITE / "assets", DIST / "assets")

    today = dt.date.today()
    status_rank = {"live": 0, "building": 1, "idea": 2, "paused": 3}
    apps = sorted(data["app"], key=lambda e: (status_rank.get(e["status"], 9), e["title"]))
    events = data["workshop"] + data["talk"]
    upcoming = sorted([e for e in events if e["status"] in ("planned", "confirmed")
                       and (e.date is None or e.date >= today)],
                      key=lambda e: e.date or dt.date.max)
    past = sorted([e for e in events if e["status"] == "done" or (e.date and e.date < today
                   and e["status"] != "cancelled")], key=lambda e: e.date or dt.date.min,
                  reverse=True)
    past = [e for e in past if e not in upcoming]

    am = site["amantir"]
    pillars = "".join(f"<li><strong>{esc(p['name'])}</strong> {esc(p['text'])}</li>"
                      for p in am["pillars"])
    app_grid = ("\n".join(_app_card(e) for e in apps) or
                '<p class="empty">The first apps are on the workbench. Check back soon.</p>')
    ask_us = (f' Want a workshop for your group? <a href="mailto:{esc(site["contact"])}">Get in touch</a>.'
              if site.get("contact") else "")
    up_list = ("\n".join(_event_row(e) for e in upcoming) or
               f'<li class="empty">Nothing scheduled yet.{ask_us}</li>')
    past_html = ""
    if past:
        past_html = ('<h3 class="sub">Past</h3><ul class="events past">'
                     + "\n".join(_event_row(e) for e in past) + "</ul>")

    body = f"""
<section class="hero">
  <p class="eyebrow">{esc(site['eyebrow'])}</p>
  <h1>{esc(site['headline'])}</h1>
  <p class="lede">{esc(site['lede'])}</p>
  <p class="areas">{''.join(f'<span class="chip area-{a}">{AREA_LABEL[a]}</span>' for a in AREA_LABEL)}</p>
</section>

<section id="apps">
  <h2>Microapps</h2>
  <p class="intro">{esc(site['apps_intro'])}</p>
  <div class="grid">{app_grid}</div>
</section>

<section id="events">
  <h2>Workshops &amp; talks</h2>
  <p class="intro">{esc(site['events_intro'])}</p>
  <ul class="events">{up_list}</ul>
  {past_html}
</section>

<section id="amantir" class="amantir">
  <h2>{esc(am['name'])}</h2>
  <p class="lede">{esc(am['lede'])}</p>
  <ul class="pillars">{pillars}</ul>
  <p class="note">{esc(am['note'])}</p>
</section>
"""
    (DIST / "index.html").write_text(_page(site, "", body))

    app_titles = {e.slug: e["title"] for e in data["app"]}
    for kind, items in data.items():
        for e in items:
            out = DIST / KINDS[kind] / e.slug / "index.html"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(_page(site, e["title"], _detail(e, app_titles), 2, e["summary"]))

    (DIST / "404.html").write_text(_page(site, "Not found",
        '<section class="hero"><h1>Lost, but curious.</h1>'
        '<p class="lede">That page isn\'t here. <a href="/">Head home</a>.</p></section>'))
    (DIST / "registry.json").write_text(json.dumps(registry(site, data), indent=2, default=str))
    (DIST / "llms.txt").write_text(llms_txt(site, data))
    return DIST


def _detail(e: Entry, app_titles: dict) -> str:
    rows = []
    if e.kind == "app":
        rows += [("Area", AREA_LABEL.get(e["area"], e["area"])), ("Status", e["status"])]
        links = " ".join(x for x in [_link(e["url"], "Open the app"), _link(e["repo"], "Source")] if x)
    else:
        rows += [("When", f"{_date(e)} {e['time']}".strip()),
                 ("Where", ", ".join(x for x in [e["event"], e["location"]] if x) or "TBA"),
                 ("Status", e["status"])]
        if e.kind == "workshop":
            rows += [("Format", e["format"]), ("Duration", e["duration"]), ("For", e["audience"])]
            links = " ".join(x for x in [_link(e["register"], "Register"),
                                         _link(e["materials"], "Materials")] if x)
        else:
            links = " ".join(x for x in [_link(e["slides"], "Slides"),
                                         _link(e["video"], "Video")] if x)
        used = [a for a in e.data.get("apps", []) if a in app_titles]
        if used:
            rows.append(("Apps", ", ".join(app_titles[a] for a in used)))
    dl = "".join(f"<dt>{esc(k)}</dt><dd>{esc(str(v))}</dd>" for k, v in rows if v)
    kind_label = {"app": "Microapp", "workshop": "Workshop", "talk": "Talk"}[e.kind]
    return f"""<article class="detail">
  <p class="eyebrow">{kind_label}{' · draft' if e.draft else ''}</p>
  <h1>{esc(e['title'])}</h1>
  <p class="lede">{esc(e['tagline'] if e.kind == 'app' and e['tagline'] else e['summary'])}</p>
  <dl>{dl}</dl>
  {f'<p class="links">{links}</p>' if links else ''}
  <div class="prose">{_paras(e['body'])}</div>
  <p><a href="../../index.html">← Back to {esc('Estel Labs')}</a></p>
</article>"""


def registry(site: dict, data: dict[str, list[Entry]]) -> dict:
    return {
        "name": site["name"],
        "generated": dt.date.today().isoformat(),
        **{KINDS[k]: [{"slug": e.slug, **{kk: vv for kk, vv in e.data.items() if kk != "body"}}
                      for e in v] for k, v in data.items()},
    }


def llms_txt(site: dict, data: dict[str, list[Entry]]) -> str:
    lines = [f"# {site['name']}", "", f"> {site['description']}", ""]
    for k, items in data.items():
        lines.append(f"## {KINDS[k].capitalize()}")
        for e in items:
            when = f" ({e.date.isoformat()})" if e.date else ""
            lines.append(f"- [{e['title']}](/{KINDS[k]}/{e.slug}/){when}: {e['summary']}")
        lines.append("")
    return "\n".join(lines)
