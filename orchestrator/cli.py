"""estel — the orchestrator CLI for Estel Labs."""
from __future__ import annotations

import argparse
import functools
import http.server
import socketserver
import sys

from . import agent, build as builder
import datetime as dt

from .content import (KINDS, ROOT, TASK_STATUSES, check, coerce, create, find, find_task, load,
                      load_all, load_plans, save, save_plan, task_due)


def cmd_status(a):
    print(agent.brief(a.days))


def cmd_list(a):
    kinds = [a.kind] if a.kind else list(KINDS)
    for k in kinds:
        items = load(k)
        print(f"\n{KINDS[k]} ({len(items)})")
        for e in items:
            extra = e["date"] if k != "app" else e["area"]
            flag = "  draft" if e.draft else ""
            print(f"  {e.ref:<38} {e['status']:<10} {str(extra):<12}{flag}  {e['title']}")


def cmd_new(a):
    extra = {}
    if a.kind != "app":
        extra = {"date": a.date or "", "location": a.location or ""}
        if a.kind == "talk":
            extra["event"] = a.event or ""
    else:
        extra = {"area": a.area or "community", "tagline": a.tagline or ""}
    e = create(a.kind, a.title, **extra)
    print(f"created {e.path.relative_to(ROOT)}  ({e.ref}, draft)")
    print(f"next: ./estel set {e.ref} summary='...' draft=false")


def cmd_set(a):
    e = find(a.ref)
    for pair in a.pairs:
        if "=" not in pair:
            raise SystemExit(f"expected key=value, got {pair!r}")
        k, v = pair.split("=", 1)
        e.data[k] = coerce(v, e.data.get(k))
    save(e)
    problems = [p for p in check() if e.path.name in p]
    print(f"updated {e.ref}")
    for p in problems:
        print(f"  ! {p}")


def cmd_check(a):
    problems = check()
    for p in problems:
        print(f"! {p}")
    counts = {k: len(v) for k, v in load_all().items()}
    print(f"{'ok' if not problems else f'{len(problems)} problem(s)'} — "
          + ", ".join(f"{n} {KINDS[k]}" for k, n in counts.items()))
    sys.exit(1 if problems else 0)


def cmd_build(a):
    if check() and not a.force:
        cmd_check(a)
    out = builder.build(drafts=a.drafts)
    print(f"built {out.relative_to(ROOT)}/{' (with drafts)' if a.drafts else ''}")


def cmd_serve(a):
    out = builder.build(drafts=not a.no_drafts)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(out))
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("127.0.0.1", a.port), handler) as httpd:
        print(f"serving http://127.0.0.1:{a.port}  (drafts {'hidden' if a.no_drafts else 'shown'}; Ctrl-C to stop)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


def cmd_tasks(a):
    today = dt.date.today()
    for p in load_plans():
        if a.plan and p.slug != a.plan:
            continue
        tasks = [t for t in p.tasks if (a.all or t.get("status", "todo") not in ("done", "dropped"))
                 and (not a.app or t.get("app") == a.app) and (not a.track or t.get("track") == a.track)]
        tasks.sort(key=lambda t: task_due(t) or dt.date.max)
        print(f"\n{p.data.get('title', p.slug)}  [{p.slug}]  {p.data.get('start', '')} → {p.data.get('end', '')}")
        done = sum(t.get("status") == "done" for t in p.tasks)
        print(f"  {done}/{len(p.tasks)} done")
        for t in tasks:
            due = task_due(t)
            flag = " OVERDUE" if due and due < today and t.get("status") != "done" else ""
            print(f"  {p.slug}/{t['id']:<8} {t.get('status', 'todo'):<8} {str(due or ''):<11} "
                  f"{t.get('app', ''):<14} {t.get('track', ''):<8} {t['title']}{flag}")


def cmd_task(a):
    plan, t = find_task(a.ref)
    for pair in a.pairs:
        if "=" not in pair:
            raise SystemExit(f"expected key=value, got {pair!r}")
        k, v = pair.split("=", 1)
        t[k] = v
    if t.get("status", "todo") not in TASK_STATUSES:
        raise SystemExit(f"status must be one of {TASK_STATUSES}")
    save_plan(plan)
    print(f"{a.ref}: {t.get('status', 'todo')} — {t['title']}")


def cmd_done(a):
    a.pairs = ["status=done"]
    cmd_task(a)


def cmd_brief(a):
    print(agent.brief(a.days))


def cmd_ask(a):
    print(agent.ask(" ".join(a.prompt), effort=a.effort))


def main(argv=None):
    p = argparse.ArgumentParser(prog="estel", description="Orchestrate Estel Labs apps, workshops and talks.")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("status", help="overview: apps, upcoming events, what needs attention")
    s.add_argument("--days", type=int, default=90)
    s.set_defaults(fn=cmd_status)

    s = sub.add_parser("list", help="list entries")
    s.add_argument("kind", nargs="?", choices=list(KINDS))
    s.set_defaults(fn=cmd_list)

    s = sub.add_parser("new", help="create an app, workshop or talk (starts as a draft)")
    s.add_argument("kind", choices=list(KINDS))
    s.add_argument("title")
    s.add_argument("--date", help="YYYY-MM-DD")
    s.add_argument("--location")
    s.add_argument("--event", help="talks: the conference or meetup")
    s.add_argument("--area", choices=["health", "community", "climate", "local", "learning", "science", "sport"])
    s.add_argument("--tagline")
    s.set_defaults(fn=cmd_new)

    s = sub.add_parser("set", help="update fields: estel set talk/my-talk status=done slides=https://...")
    s.add_argument("ref", help="kind/slug")
    s.add_argument("pairs", nargs="+", metavar="key=value")
    s.set_defaults(fn=cmd_set)

    s = sub.add_parser("check", help="validate content")
    s.set_defaults(fn=cmd_check)

    s = sub.add_parser("build", help="build the static site into dist/")
    s.add_argument("--drafts", action="store_true", help="include drafts")
    s.add_argument("--force", action="store_true", help="build even if check fails")
    s.set_defaults(fn=cmd_build)

    s = sub.add_parser("serve", help="build with drafts and preview locally")
    s.add_argument("--port", type=int, default=8787)
    s.add_argument("--no-drafts", action="store_true")
    s.set_defaults(fn=cmd_serve)

    s = sub.add_parser("tasks", help="open tasks across plans (internal, never published)")
    s.add_argument("--plan"); s.add_argument("--app"); s.add_argument("--track")
    s.add_argument("--all", action="store_true", help="include done/dropped")
    s.set_defaults(fn=cmd_tasks)

    s = sub.add_parser("task", help="update a task: estel task launch-2026-12/rs-1 status=doing owner=me")
    s.add_argument("ref", help="plan/task-id")
    s.add_argument("pairs", nargs="+", metavar="key=value")
    s.set_defaults(fn=cmd_task)

    s = sub.add_parser("done", help="mark a task done: estel done launch-2026-12/rs-1")
    s.add_argument("ref")
    s.set_defaults(fn=cmd_done)

    s = sub.add_parser("brief", help="Markdown state of the lab, for any agent to read")
    s.add_argument("--days", type=int, default=90)
    s.set_defaults(fn=cmd_brief)

    s = sub.add_parser("ask", help="ask Claude to plan or draft using the brief (optional; needs `anthropic`)")
    s.add_argument("prompt", nargs="+")
    s.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"])
    s.set_defaults(fn=cmd_ask)

    a = p.parse_args(argv)
    a.fn(a)
