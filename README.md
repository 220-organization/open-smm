# Open SMM

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![React 18](https://img.shields.io/badge/react-18-61dafb.svg)](https://react.dev/)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)

**Open SMM** is an open-source **short-form social media manager**: when a photo or video is posted to a designated Telegram group, it downloads the media, analyzes it with **Anthropic Claude** (same API pattern as `admin-bot`), renders a polished **9:16** MP4 (Ken Burns, hook overlay, optional music bed), generates **TikTok** and **Instagram Reels** captions, sends everything to the owner for **explicit YES approval**, then publishes via **Postiz** (Instagram + TikTok).

---

## Features

| Area | Capabilities |
|------|----------------|
| **Telegram trigger** | Photo / video in a configured group starts the pipeline; first reply: `Processing new media into short video post...` |
| **AI** | Claude `claude-sonnet-4-6` via `https://api.anthropic.com/v1/chat/completions` + `x-api-key`; usage rows in `ai_usage`; billing-error throttled alerts |
| **Video** | FFmpeg → 1080×1920, Ken Burns on stills, scale+crop on video, bold hook text first ~3s, optional `data/music/` bed |
| **Captions** | TikTok (short + hashtags) + Reels (longer + emojis); few-shot learning table `ai_few_shots` after each approval |
| **Approval** | Owner chat: inline **YES — Post** (explicit YES), Regenerate, Reject |
| **Posting** | Postiz public API: `POST /upload` then `POST /posts` (`type: now`) with Instagram + TikTok settings |
| **Dashboard** | React 18: Inbox, job detail (+ inline video `/api/jobs/{id}/video`), posts, brand voice editor |
| **Stack** | FastAPI, PostgreSQL 16, Flyway, Docker Compose, nginx — same layout as [open-ems](https://github.com/220-organization/open-ems) |

---

## Architecture

```
┌────────────────────────────┐
│   React UI (9241 → 80)     │
│   Inbox · Jobs · Posts     │
└─────────────┬──────────────┘
              │ /api → proxy
┌─────────────▼──────────────┐
│   FastAPI (9240 → 8090)    │
│   Telegram bot + pipeline  │
│   Claude + FFmpeg + Postiz │
└─────────────┬──────────────┘
              │ asyncpg
┌─────────────▼──────────────┐
│   PostgreSQL 16 (5434)     │
└────────────────────────────┘
```

---

## Quick start

### Docker Compose (recommended)

```bash
cp .env.example .env
# Fill TELEGRAM_*, ANTHROPIC_API_KEY, POSTIZ_* (see below)
./run-docker.sh                # up stack, then tail -f api logs (Ctrl+C = stop tail only)
# or: docker compose up -d --build
./run-docker.sh logs           # same as after default `up`: docker compose logs -f api
# OPEN_SMM_DOCKER_NO_FOLLOW=1 ./run-docker.sh  — bring stack up and return (no tail)
./run-docker.sh down           # stop stack
```

- **UI:** http://localhost:9241/
- **API docs:** http://localhost:9240/docs
- **DB:** `localhost:5434` (`opensmm` / `opensmm`)

### Local API + CRA UI

```bash
./run-local.sh              # default: db + migrate + UI (bg); API logs in this terminal + var/log/run-local-api.log
./run-local.sh infra        # db + migrate only
./run-local.sh api          # db + migrate + uvicorn in the foreground (reload)
```

---

## Environment variables

| Variable | Required | Description |
|----------|----------|-------------|
| `TELEGRAM_BOT_TOKEN` | Yes | Stage support values are in `.env.example`; copy into **`.env`** (gitignored) |
| `TELEGRAM_SOURCE_CHAT_ID` | Yes | Stage `staffchat_id` (`admin-bot/config/config-stage.yaml`) |
| `TELEGRAM_OWNER_CHAT_ID` | Yes | Same staff chat for local dev unless you use a private approval chat |
| `ANTHROPIC_API_KEY` | Yes* | Claude API key (`x-api-key`) |
| `ANTHROPIC_MODEL_VISION` / `ANTHROPIC_MODEL_TEXT` | No | Default `claude-sonnet-4-6` |
| `AI_AGENT_ENABLED` | No | `1`/`0` / `true`/`false` |
| `POSTIZ_BASE_URL` | Yes* | e.g. `https://api.postiz.com/public/v1` or self-hosted `/api/public/v1` |
| `POSTIZ_API_KEY` | Yes* | Postiz **Authorization** header value |
| `POSTIZ_INSTAGRAM_INTEGRATION_ID` | Yes* | Channel / integration id |
| `POSTIZ_TIKTOK_INTEGRATION_ID` | Yes* | TikTok integration id |
| `DATABASE_URL` | No | Default in compose for `opensmm` |

\*Required for full pipeline (Anthropic / Postiz); API and UI still run without them for development. Set Telegram in **`.env`** (see `.env.example` for stage support values).

---

## Postiz payload

- Upload: `POST {POSTIZ_BASE_URL}/upload` (multipart `file`).
- Publish: `POST {POSTIZ_BASE_URL}/posts` with `type: now` and `posts[]` per integration. See [Postiz docs — Create Post](https://docs.postiz.com/public-api/posts/create).

Instagram `post_type` defaults to `post` (vertical video). Adjust `POSTIZ_INSTAGRAM_POST_TYPE` if your Postiz version supports reel-specific enum values.

### Instagram via Postiz (registration checklist)

1. **Postiz:** Sign up (cloud or self-hosted), open the dashboard, create or open your workspace.
2. **Instagram account:** Use an **Instagram Business** or **Creator** account (not a personal-only profile). Link it to a **Facebook Page** in Meta Business Suite if Postiz asks for it.
3. **Connect in Postiz:** Add an **Instagram** channel/integration; complete OAuth / Meta login; ensure the integration shows as active.
4. **Copy IDs into `.env` on the API host:**
   - `POSTIZ_BASE_URL` — your Postiz API origin (e.g. `https://api.postiz.com/public/v1` or your self-hosted `/api/public/v1`).
   - `POSTIZ_API_KEY` — the **Authorization** header value from Postiz (API key / token).
   - `POSTIZ_INSTAGRAM_INTEGRATION_ID` — the integration id for Instagram from Postiz (string/id shown in the UI or API).
5. **TikTok (optional):** Same pattern with `POSTIZ_TIKTOK_INTEGRATION_ID`.
6. **Redeploy or restart** the `api` container / process so env vars load.

If `POSTIZ_BASE_URL` or `POSTIZ_API_KEY` is empty, approval still works but publishing returns an error until these are set.

---

## CI / deploy

GitHub Actions (`.github/workflows/deploy.yml`) packs the repo, copies `.env` from secrets, and runs `docker compose up -d --build` under `/220/open-smm` on `DEPLOY_HOST`.

**Secrets:** `DEPLOY_HOST`, `PRIVATE_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_SOURCE_CHAT_ID`, `TELEGRAM_OWNER_CHAT_ID`, `ANTHROPIC_API_KEY`, `POSTIZ_BASE_URL`, `POSTIZ_API_KEY`, `POSTIZ_INSTAGRAM_INTEGRATION_ID`, `POSTIZ_TIKTOK_INTEGRATION_ID`.

---

## Tests

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
pytest
```

---

## Related

- **[open-ems](https://github.com/220-organization/open-ems)** — Energy stack (same Docker / FastAPI / React layout).
- **admin-bot** — Anthropic billing / usage patterns mirrored in `app/services/ai_client.py`.

---

## License

GNU General Public License v3.0 — see [LICENSE](LICENSE).
