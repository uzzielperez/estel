"""Agent-facing helpers.

`brief()` renders the whole state of the lab as Markdown. Any agent (Claude Code,
Codex, Cursor, a human) can read it with `./estel brief` and then act through the
CLI. `ask()` is an optional built-in path that sends the brief to Claude.
"""
from __future__ import annotations

import datetime as dt

from .content import STATUSES, check, load_all, load_plans, load_site, task_due

MODEL = "claude-opus-5-5"


def brief(horizon_days: int = 90) -> str:
    site = load_site()
    data = load_all()
    today = dt.date.today()
    out = [f"# {site['name']} — orchestrator brief ({today.isoformat()})", ""]

    out.append("## Apps")
    for st in STATUSES["app"]:
        items = [e for e in data["app"] if e["status"] == st]
        if items:
            out.append(f"- **{st}**: " + ", ".join(
                f"{e['title']} (`app/{e.slug}`{', draft' if e.draft else ''})" for e in items))
    if not data["app"]:
        out.append("- none yet")
    out.append("")

    events = data["workshop"] + data["talk"]
    soon = sorted([e for e in events if e.date and today <= e.date <= today + dt.timedelta(horizon_days)
                   and e["status"] != "cancelled"], key=lambda e: e.date)
    undated = [e for e in events if not e.date and e["status"] == "planned"]
    out.append(f"## Next {horizon_days} days")
    for e in soon:
        days = (e.date - today).days
        out.append(f"- {e.date.isoformat()} (in {days}d) {e.kind}: {e['title']} "
                   f"[{e['status']}] `{e.ref}`")
    if not soon:
        out.append("- nothing dated")
    if undated:
        out.append("")
        out.append("## Planned, no date yet")
        out += [f"- {e.kind}: {e['title']} `{e.ref}`" for e in undated]
    out.append("")

    week = today + dt.timedelta(days=7)
    for p in load_plans():
        open_ = [t for t in p.tasks if t.get("status", "todo") not in ("done", "dropped")]
        done = len(p.tasks) - len(open_) - sum(t.get("status") == "dropped" for t in p.tasks)
        out.append(f"## Plan: {p.data.get('title', p.slug)} ({done}/{len(p.tasks)} done, ends {p.data.get('end', '?')})")
        if p.data.get("goal"):
            out.append(f"Goal: {p.data['goal']}")
        late = [t for t in open_ if task_due(t) and task_due(t) < today]
        soon = [t for t in open_ if task_due(t) and today <= task_due(t) <= week]
        doing = [t for t in open_ if t.get("status") == "doing"]
        blocked = [t for t in open_ if t.get("status") == "blocked"]
        for label, ts in (("Overdue", late), ("Due this week", soon), ("In progress", doing), ("Blocked", blocked)):
            if ts:
                out.append(f"**{label}**")
                out += [f"- `{p.slug}/{t['id']}` {t.get('due', '')} [{t.get('app', '')}] {t['title']}"
                        for t in sorted(ts, key=lambda t: task_due(t) or dt.date.max)]
        out.append("")

    todo = []
    for e in events:
        if e.date and e["status"] == "confirmed" and 0 <= (e.date - today).days <= 21:
            if e.kind == "workshop" and not e["materials"]:
                todo.append(f"`{e.ref}` is in {(e.date - today).days}d and has no materials link")
            if e.kind == "talk" and not e["slides"]:
                todo.append(f"`{e.ref}` is in {(e.date - today).days}d and has no slides link")
        if e.date and e.date < today and e["status"] in ("planned", "confirmed"):
            todo.append(f"`{e.ref}` date has passed: mark it done (and add slides/video) or cancelled")
    for e in data["app"]:
        if e["status"] == "live" and not e["url"]:
            todo.append(f"`{e.ref}` is live but has no url")
        if e.draft and e["status"] in ("building", "live"):
            todo.append(f"`{e.ref}` is {e['status']} but still a draft (hidden on the site)")
    todo += check(data)
    out.append("## Needs attention")
    out += [f"- {t}" for t in todo] or ["- nothing"]
    out.append("")
    out.append("## How to act")
    out.append("Use `./estel new|set|tasks|task|done|check|build` (see AGENTS.md). Edit content/*.toml directly "
               "for long text (`body`). Run `./estel check` before committing.")
    return "\n".join(out)


SYSTEM = """You are the orchestrator for Estel Labs, a small lab that builds microapps for \
health, community, local life and climate, and runs workshops and talks about them. \
You get a brief of the current registry. Answer the user's request concretely. When you \
propose changes, give them as ./estel CLI commands (new, set) or as TOML snippets for \
content/<kind>/<slug>.toml, so a person or another agent can apply them. Be warm but plain; \
no hype."""


def ask(prompt: str, effort: str = "medium") -> str:
    try:
        import anthropic
    except ImportError:
        raise SystemExit("`estel ask` needs the Anthropic SDK: pip install anthropic\n"
                         "Or use any agent you like with: ./estel brief")

    client = anthropic.Anthropic()  # ANTHROPIC_API_KEY or an `ant auth login` profile
    try:
        with client.beta.messages.stream(
            model=MODEL,
            max_tokens=64000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": effort},
            system=SYSTEM,
            messages=[{"role": "user", "content": f"{brief()}\n\n---\n\n{prompt}"}],
        ) as stream:
            msg = stream.get_final_message()
    except anthropic.AuthenticationError:
        raise SystemExit("Not signed in: run `ant auth login` or set ANTHROPIC_API_KEY")
    except anthropic.RateLimitError:
        raise SystemExit("Rate limited; try again shortly.")
    except anthropic.APIStatusError as e:
        raise SystemExit(f"API error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError:
        raise SystemExit("Network error reaching the API.")

    if msg.stop_reason == "refusal":
        return "(The model declined this request.)"
    return "".join(b.text for b in msg.content if b.type == "text")
