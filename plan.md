open-smm — Open-Source Short-Form Social Media Manager

Goal

Sibling project to open-ems/README.md, reusing the exact same stack (FastAPI 3.11 + asyncpg + PostgreSQL 16 + Flyway + React 18 + Recharts + Framer Motion + Docker Compose + nginx + GitHub Actions). Pipeline:

flowchart LR
tg[Telegram source group] -->|photo/video| bot[Telegram bot listener]
bot --> dl[Media downloader]
dl --> an["AI analyzer<br/>Claude claude-sonnet-4-6<br/>vision via x-api-key"]
an --> rn[FFmpeg renderer<br/>9:16, Ken Burns,<br/>music, overlays]
an --> cap[Caption gen<br/>TikTok + Reels]
rn --> appr[Owner approval<br/>private chat]
cap --> appr
appr -->|YES| pub[Postiz publisher]
pub --> ig[Instagram Reel]
pub --> tt[TikTok video]
pub --> log[(post + metrics<br/>history)]

Target location





New repo at /Users/maksym_pavlov/git/open-smm (sibling of activecharge).



Same layout as open-ems/: app/, app/routers/, app/services/, db/migration/postgres/common/, ui/src/, docker/, scripts/, tests/, .github/workflows/.

Stack choices (defaults; pluggable)





AI vision + text: Anthropic Claude claude-sonnet-4-6 for both vision analysis and caption generation — same subscription as admin-bot/src/ai-reply-helper.ts (one API key shared across both bots). Provider behind an interface so OpenAI / local Ollama can be swapped later.



Video rendering: FFmpeg via ffmpeg-python (Ken Burns zoom/pan, crossfade, drawtext overlays, audio bed mix). Optional plugin slot for external AI-video APIs (Runway / Replicate) toggled via env.



Telegram: python-telegram-bot >= 21 (async, fits FastAPI lifespan like the schedulers in open-ems/app/main.py).



Posting: Postiz REST API as primary publisher; abstract Publisher interface with PostizPublisher / MixpostPublisher implementations.



Music: local royalty-free library under data/music/ + per-job suggested trending sound string (text only, since TikTok has no public sounds API).



Ports: API 9240 → 8090, UI 9241 → 80, DB 5434 → 5432 (avoid clash with open-ems 9220/9221/5433 and OCPI 9230).

AI subscription (1:1 parity with admin-bot)

Reuse the exact contract that already runs in production for admin-bot. Implemented in app/services/ai_client.py, mirroring admin-bot/src/ai-reply-helper.ts:





Endpoint + auth: POST https://api.anthropic.com/v1/chat/completions with header x-api-key: <key>. Same OpenAI-compatible shape (messages[], choices[0].message.content, usage.input_tokens / usage.output_tokens). Vision blocks via Anthropic-compat image_url content parts.



Model: default claude-sonnet-4-6; overridable to claude-haiku-4-5 (cheap captions) or claude-opus-4-6 (heavy analysis) via ANTHROPIC_MODEL_VISION / ANTHROPIC_MODEL_TEXT.



Key resolution order: settings.ANTHROPIC_API_KEY env → app/config.yaml ai_agent.anthropic_api_key → hardcoded test fallback (same constant pattern as DEFAULT_ANTHROPIC_API_KEY at admin-bot/src/ai-reply-helper.ts:19; README will warn that the fallback is for tests only and must be rotated for prod).



Enable switch: env AI_AGENT_ENABLED (1/0/true/false/yes/no/on/off) wins over YAML ai_agent.enabled. When disabled, services short-circuit and the bot replies "AI agent disabled" instead of generating.



Cost tracking: COST_PER_1M_INPUT = 3, COST_PER_1M_OUTPUT = 15 (Sonnet). Each successful call inserts a row into ai_usage (input_tokens, output_tokens, cost_usd, created_at).



Billing-error handling: if response status is 400/402/429 and body matches /credit balance is too low|plans\s*&\s*billing|upgrade or purchase credits|insufficient credits/i, send a throttled (30 min cooldown) Telegram alert to TELEGRAM_OWNER_CHAT_ID — same notifyStaffAboutAnthropicBillingIssue logic.



Few-shot learning: caption_generator.py loads up to 500 most recent rows from ai_few_shots (original user-submitted media caption + the caption that was actually approved + platform) and injects them as alternating user/assistant turns before the new request — same MAX_CONTEXT_CONVERSATIONS = 500 pattern.



Startup info: at FastAPI lifespan start, send to TELEGRAM_OWNER_CHAT_ID a Markdown summary: model, AI_AGENT enabled flag, few-shot count, est tokens & USD per request, $X.XX over last 30 days — equivalent of sendAiStartupInfoToStaff.

This makes the same Anthropic billing account visible from both projects (one dashboard, one budget) and lets the same prompt-engineering primitives be re-used.

Backend layout (app/)

Mirror file conventions from open-ems/app/:





app/main.py — FastAPI app + lifespan that starts the Telegram bot polling task, the ai_client.send_startup_info() call, and APScheduler-style background loops (analytics fetch, retry queue), following the pattern in lines 43–254 of open-ems/app/main.py.



app/settings.py — env vars: TELEGRAM_BOT_TOKEN, TELEGRAM_SOURCE_CHAT_ID, TELEGRAM_OWNER_CHAT_ID, ANTHROPIC_API_KEY, ANTHROPIC_MODEL_VISION=claude-sonnet-4-6, ANTHROPIC_MODEL_TEXT=claude-sonnet-4-6, AI_AGENT_ENABLED, AI_AGENT_FEW_SHOT_LIMIT=500, AI_AGENT_MAX_OUTPUT_TOKENS=400, POSTIZ_BASE_URL, POSTIZ_API_KEY, MUSIC_LIBRARY_DIR, RENDER_DURATION_SEC=22, BRAND_VOICE_ID=default, DATABASE_URL.



app/db.py, app/models.py, app/schemas.py — same SQLAlchemy 2 + asyncpg pattern as open-ems.



app/telegram_bot.py — python-telegram-bot Application; handler for MessageHandler(filters.PHOTO | filters.VIDEO) in TELEGRAM_SOURCE_CHAT_ID; replies with the mandatory hook string "Processing new media into short video post..." and creates a media_jobs row.



app/telegram_approval.py — sends rendered MP4 + both captions + inline keyboard [Approve & Post] [Regenerate] [Reject] to owner; CallbackQueryHandler updates the approvals row, on YES inserts an ai_few_shots row (analysis subject → approved caption) and triggers publisher.publish(job_id) only on explicit YES.



app/services/





ai_client.py — shared Anthropic client (see "AI subscription" section). Public API: analyze_image(path, prompt), chat(messages, max_tokens), send_startup_info(), notify_billing_issue(snippet), record_usage(input, output).



media_downloader.py — bot.get_file() → var/jobs/<job_id>/raw/*.



media_analyzer.py — calls ai_client.analyze_image() with claude-sonnet-4-6 vision; persists {subject, mood, theme, story_arc, hook_idea, quality_ok} JSON. If quality_ok=false, bot replies asking for clarification (per rule "If media is low quality or unclear, ask for clarification").



caption_generator.py — two prompts (TikTok punchy 5–8 hashtags + CTA; Reels longer w/ emojis); few-shot examples from ai_few_shots filtered by platform & active brand_voice_id; returns {text, hashtags[], suggested_sound}.



video_renderer.py — FFmpeg graph: scale + crop to 1080×1920, zoompan for Ken Burns, xfade for crossfades, drawtext for bold hook overlay timed to first 3 s, amix for music bed, total 15–30 s.



posting/publisher.py — abstract base; posting/postiz_client.py — httpx client posting to Postiz /api/v1/posts with per-integration settings (Instagram = Reel, public, comments on; TikTok = public, allow comments/duet/stitch). posting/mixpost_client.py — alt impl.



brand_voice.py — loads/saves brand profile rows.



app/routers/ — REST + minimal SSE for the dashboard:





jobs.py (GET /jobs, GET /jobs/{id}, POST /jobs/{id}/regenerate)



approvals.py (POST /jobs/{id}/approve, POST /jobs/{id}/reject — same actions as Telegram buttons, idempotent)



posts.py (GET /posts, GET /posts/{id}/metrics)



brand.py (GET/POST /brand-voices)



health.py



app/jobs/metrics_poller.py — periodic Postiz metrics fetch (background task started in lifespan, same shutdown pattern as schedulers in open-ems).

Database (Flyway, db/migration/postgres/common/)

Files numbered V1__init.sql, V2__brand_voices.sql, …





media_jobs (id pk, source_chat_id, source_message_id, telegram_file_ids text[], raw_dir, status, created_at, updated_at)



media_analysis (job_id pk fk, subject, mood, theme, story, hook_idea, quality_ok bool, raw_json jsonb)



rendered_videos (job_id pk fk, mp4_path, duration_sec, width, height, render_params jsonb, bytes)



captions (id pk, job_id fk, platform, text, hashtags text[], suggested_sound, lang)



approvals (job_id pk fk, owner_chat_id, decision enum('pending','approved','rejected','regenerate'), decided_at, telegram_message_id)



posts (id pk, job_id fk, platform enum('instagram','tiktok'), postiz_post_id, external_url, status, posted_at)



post_metrics (post_id fk, views, likes, comments, shares, fetched_at)



brand_voices (id pk, name, tone, example_captions text[], active bool)



ai_usage (id pk, input_tokens int, output_tokens int, cost_usd numeric(10,6), created_at) — analog of admin-bot ai_usage, used for getAiCostLast30Days equivalent.



ai_few_shots (id pk, brand_voice_id fk, platform enum('instagram','tiktok'), media_subject text, original_caption text, approved_caption text, created_at) — analog of conversation_history; populated on every YES approval so the next caption gets better.

Frontend (ui/, React 18) — minimal dashboard

Same package.json deps as open-ems/ui/package.json. Pages:





/ Inbox — pipeline view of recent jobs with status chips (downloaded → analyzed → rendered → awaiting approval → posted). Inline approve/reject buttons mirroring Telegram actions.



/jobs/:id — <video> preview of the rendered MP4, both captions side-by-side, raw analysis JSON, regenerate button.



/posts — published feed with Recharts time-series of metrics per platform.



/brand — brand voice editor (tone, example captions).



i18n scaffolding (en/uk/pl) copied from open-ems/ui/src/locales/.

Infra





Dockerfile — based on open-ems/Dockerfile, but add ffmpeg to the apt-install line (keep openjdk-21-jre-headless for Flyway). Volume var/jobs for rendered media.



Dockerfile.ui — copy of open-ems/Dockerfile.ui verbatim.



docker-compose.yml — same shape as open-ems/docker-compose.yml; services db, migrate, api, web. New var_jobs named volume mounted into api. Ports 9240/9241/5434.



.github/workflows/deploy.yml — clone of open-ems/.github/workflows/deploy.yml, secrets renamed (TELEGRAM_BOT_TOKEN, TELEGRAM_SOURCE_CHAT_ID, TELEGRAM_OWNER_CHAT_ID, ANTHROPIC_API_KEY, POSTIZ_API_KEY, DEPLOY_HOST, PRIVATE_KEY). The ANTHROPIC_API_KEY secret is the same value already configured for admin-bot deployment.



run-local.sh — copy + adapt port numbers.



.env.example, .gitignore, LICENSE (GPLv3, same as open-ems), README.md.

Tests (tests/)





test_ai_client.py — respx mock of https://api.anthropic.com/v1/chat/completions. Asserts: x-api-key header, claude-sonnet-4-6 model, env override AI_AGENT_ENABLED=0 short-circuits to None, billing-error response (HTTP 402, body "credit balance is too low") inserts no ai_usage row and triggers a single owner alert (second call within 30 min suppressed), happy-path inserts ai_usage with correct cost_usd = input/1e6*3 + output/1e6*15.



test_media_analyzer.py — mocks ai_client.analyze_image, asserts JSON shape and quality_ok=false branch sends clarification message.



test_caption_generator.py — verifies platform-specific length / hashtag count rules and that up to 500 most-recent ai_few_shots rows for the active platform are injected as alternating user/assistant messages.



test_video_renderer.py — smoke render of a tiny 100×100 PNG to a 2 s MP4, asserts ffprobe output size 1080×1920.



test_publisher_postiz.py — respx mock of Postiz API, asserts payload per platform (Reel vs TikTok flags).



test_telegram_handlers.py — uses python-telegram-bot Application test harness; ensures the literal hook "Processing new media into short video post..." is sent and approval requires explicit YES callback, on YES inserts ai_few_shots row.

Agent system prompt

Embed the user-provided role/workflow as a constant in app/services/agent_prompts.py (SHORT_FORM_AGENT_SYSTEM_PROMPT) and inject it into every Claude caption/analysis call so the brand rules (strong 3-second hook, never post without YES, ask for clarification on low quality, consistent voice, log post details) are enforced at LLM level and at code level (validators in services).

README

Mirror open-ems/README.md sections: badges, features table, architecture diagram, quick start, env vars, CI/CD, API reference, contributing, related projects (link back to open-ems), GPLv3 license.

Out of scope (explicit)





Direct Meta Graph / TikTok Content Posting API integrations — delegated to Postiz.



Trending sounds discovery (TikTok has no public API) — only suggestion strings produced by the LLM.



Multi-tenant SaaS / auth — single-owner self-hosted, like open-ems.

