# devpulse

[![ci](https://github.com/SammySN-car/devpulse/actions/workflows/ci.yml/badge.svg)](https://github.com/SammySN-car/devpulse/actions/workflows/ci.yml)

A Discord bot that gathers what is moving in tech - new releases, rising GitHub
repos, Show HN posts, dev.to articles - and judges every item with an open-weight
model (qwen2.5:7b) running **locally** through Ollama. Each day it posts one
digest: the top 5 items for your stack, one sleeper pick (high quality, low hype,
scored by arithmetic, not vibes), and new releases from your watchlist.

## Why open

Everything runs on-device: collectors call free public APIs, the judge runs on
your own machine, and results live in a local SQLite file. No cloud inference, no
subscription, nothing you fetch leaves the machine.

## Setup

1. Install Python 3.11+ and [Ollama](https://ollama.com); then `ollama pull qwen2.5:7b`
2. Create a Discord application, invite the bot, copy the token
3. `python -m pip install -e ".[dev]"`
4. Copy `.env.example` to `.env` and fill in token, channel id, owner id, watchlist
   (variables set in the real environment override `.env`, so a container can skip the file;
   `DISCORD_BOT_TOKEN` and `DIGEST_CHANNEL_ID` are required)
5. `devpulse` - the digest posts at DIGEST_TIME every day

Each digest covers only what is new since the last run: items judged in this run and
releases first seen in it. A day with nothing new posts `no new items worth your time today`.

## Commands

| Command | What it does |
|---|---|
| `/dig <topic>` | search stored verdicts (literal substring, max 100 chars, top 10) |
| `/sleeper` | top sleeper picks from the last 7 days |
| `/releases` | recent watchlist releases |
| `/status` | last run, store counts (items / judged / pending), judge health (Ollama reachable, model pulled) |
| `/refresh` | owner-only: run a digest now (refused while another run is in progress) |

## Optional settings

| Variable | Default | Purpose |
|---|---|---|
| `OLLAMA_URL` | `http://localhost:11434` | judge endpoint, e.g. a GPU box on your LAN |
| `DEVPULSE_DB` | `devpulse.db` | SQLite file path |
| `RETENTION_DAYS` | `0` | after each run, delete items (and verdicts) fetched more than N days ago; `0` keeps everything |

Malformed integer settings fail at startup with the variable name in the error.

## Roadmap

Today the digest sends **TOP 5**: a Discord message is capped at 2000 characters,
so the ranked, judged list has to fit in one post. Next iterations will widen
that budget - think top 50 across a thread or paginated messages - richer verdict
formats, and a packaged deploy so anyone can run their own instance for their
own circle.

## Development

- `pytest` runs the hermetic suite (no network, no model); CI runs it with `ruff check .`
  on Ubuntu and Windows for every push and pull request
- `pytest -m live` hits real APIs and local Ollama (manual only)
- `ruff check .` - lint

MIT licensed. Built for the Hacktoberfest 2026 Weekend Challenge.
