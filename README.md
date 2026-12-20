# Estel Labs

Small tools for health, community and a cooler planet.

Estel Labs builds **microapps**: focused apps for one real need in one real place. It also
runs **workshops and talks** so more people can build their own. Every app is built on
**Amantir**, our toolkit. Estel Labs is a lab of **ChamiNxt**.

This repo holds the orchestrator: one registry of every app, workshop and talk, a CLI to
manage it, and the public site built from it.

## Quick start

```sh
./estel brief                  # what's going on, what needs attention
./estel new talk "My talk" --event "PyData" --date 2027-03-10
./estel set talk/my-talk summary="..." draft=false
./estel serve                  # preview at http://127.0.0.1:8787
```

You only need Python 3.11+. There are no other dependencies.

## Working with agents

Any coding agent can run the lab. Point it at this repo. It reads `AGENTS.md`
(Claude Code reads it through `CLAUDE.md`), runs `./estel brief`, and makes changes
through the CLI or by editing `content/*.toml`. The site also publishes `registry.json`
and `llms.txt`, so outside agents can read what Estel offers.

`./estel ask "..."` is a built-in shortcut that sends the brief to Claude (`claude-opus-5-5`).
It needs `pip install anthropic` and `ant auth login` (or `ANTHROPIC_API_KEY`).

## Layout

```
content/site.toml        site copy (hero, Amantir, ChamiNxt)
content/{apps,workshops,talks}/*.toml   the registry
orchestrator/            CLI, validator, site builder, agent brief
site/assets/             CSS and logo
dist/                    built site (git-ignored)
wrangler.jsonc           Cloudflare Workers static assets config
```

## Deploy (Cloudflare)

Pushing to `main` runs `./estel check`, builds, and deploys with Wrangler. The deploy step
needs two repository secrets: `CLOUDFLARE_API_TOKEN` (with the "Edit Cloudflare Workers"
template) and `CLOUDFLARE_ACCOUNT_ID`. Until those exist, CI only checks and builds.

To deploy by hand: `./estel build && npx wrangler deploy`.
