# Estel Labs: instructions for agents

This repo is the single source of truth for every Estel Labs microapp, workshop and talk,
and the site that shows them. You are the orchestrator, whichever agent you are (Claude Code,
Codex, Cursor, Gemini, or a person).

## Start every session with

```
./estel brief        # state of the lab + what needs attention
```

## Content model

Each entry is one TOML file. The filename is the slug; refer to entries as `kind/slug`.

| kind | folder | statuses |
|---|---|---|
| app | `content/apps/` | idea, building, live, paused |
| workshop | `content/workshops/` | planned, confirmed, done, cancelled |
| talk | `content/talks/` | planned, confirmed, done, cancelled |

- `draft = true` keeps an entry off the public site (it still shows in `./estel serve`).
- App `area` is one of health, community, climate, local, learning, science, sport.
- Dates are `YYYY-MM-DD`. Workshops and talks link apps by slug in `apps = [...]`.
- Plans live in `content/plans/<slug>.toml` as `[[tasks]]` (id, title, app, track, due, status,
  owner, notes). Tracks: product, launch, market, funding, ops. Plans are never rendered on the
  site, but this repo is public: keep client names, prices and secrets out of them.
- Long text goes in `body` (blank line = new paragraph). Site copy is in `content/site.toml`.

## Commands

```
./estel status | list [kind] | check
./estel new app "Title" --area climate --tagline "..."
./estel new workshop "Title" --date 2027-02-14 --location "Geneva"
./estel new talk "Title" --event "PyCon" --date 2027-04-02
./estel set talk/<slug> status=done slides=https://... video=https://...
./estel tasks [--app rollsense] [--track market] [--all]
./estel task launch-2026-12/rs-3 status=doing owner=uzziel
./estel done launch-2026-12/rs-3
./estel build [--drafts]      # dist/
./estel serve                 # http://127.0.0.1:8787, drafts shown
./estel ask "plan next quarter's workshops"   # optional, needs `pip install anthropic`
```

## Rules

- Run `./estel check` before you commit. CI runs it too and blocks the deploy if it fails.
- Never invent dates, venues, links or attendance. If you don't know it, leave it empty
  and say so.
- New entries start as drafts; only set `draft=false` when the person says so.
- Pushing to `main` deploys the public site to Cloudflare. Ask before pushing.
- Voice: warm and plain. Curious, a little playful; no hype words, no saving-the-world talk.
- Each microapp gets its own repo (later under the org). This repo holds its entry and links.
