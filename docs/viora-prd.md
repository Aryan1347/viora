# VIORA — Product Requirements Document

| | |
|---|---|
| **Version** | 1.0 (draft for approval) |
| **Owner** | Aryan Vithal Gawade |
| **Status** | Draft — supersedes KT §16–18 |
| **Product** | YouTube Shorts creative audit |
| **V1 theme** | Upload one Short, get an honest 4-signal audit |

This PRD is intentionally build-ready: every ambiguous decision from the KT has been resolved here. Where the KT and the code disagreed, this document is the new source of truth.

---

## 1. Overview

### 1.1 Vision
VIORA tells a creator *why* a Short underperformed, not just *that* it did. It analyzes the creative content itself — hook, pacing, face presence, speech, CTA — and returns a per-signal diagnosis with a ranked list of fixes.

Long-term, VIORA becomes a category-aware creative intelligence system: every audit is measured against real high-performing Shorts in the same category, and every channel accumulates memory that compounds with each audit.

### 1.2 Problem
YouTube Studio reports outcomes (views, CTR, retention) with no creative diagnosis. VidIQ and TubeBuddy optimize metadata (titles, tags, thumbnails as SEO) and never inspect the video. Creators guess what to change.

### 1.3 Target users

| Persona | Need | Success looks like |
|---|---|---|
| **Solo creator** (primary) | "My Short flopped. What do I change in the next one?" | Gets 2–4 concrete, prioritized edits in under 2 minutes |
| **Editor / freelancer** (secondary) | A repeatable second opinion before publishing | Uploads a draft, fixes issues pre-publish |
| **Recruiter / viewer** (portfolio audience) | Understand the product in 60 seconds | Lands on a working demo, runs an audit without instructions |

### 1.4 Product principles

1. **No fabricated intelligence.** Every number shown is computed. The LLM never invents statistics or benchmark claims.
2. **Honest confidence.** Low-confidence detections say "unclear" instead of forcing a label.
3. **One path, fully working.** A narrow flow that works end to end beats a broad one that doesn't.
4. **Creators own their data.** Private storage, short retention, no accounts required.
5. **The report is the product.** Backend complexity is invisible; report clarity is the deliverable.

### 1.5 Goals (V1)

| Goal | Measure |
|---|---|
| End-to-end audit works | ≥ 95% of valid uploads complete with a report |
| Fast enough to feel alive | p50 ≤ 90s warm, p95 ≤ 240s cold |
| Report is trustworthy | 100% of displayed values traceable to computed signals |
| Demo-ready | A stranger can complete an audit on a public URL with no instructions |
| Shareable | Every completed audit has a stable, copyable link |

### 1.6 Non-goals (V1)

- Server-side video downloading, scraping, or any yt-dlp path.
- Category benchmarks, z-scores, performance tiers.
- Progressive channel memory and dashboard charts.
- Music, thumbnail OCR, comment sentiment signals.
- Login, accounts, saved history, billing.
- XGBoost, LangGraph, Qdrant, vector search.
- Native mobile apps, browser extensions.

---

## 2. Scope

### 2.1 V1 — "Upload → Audit"

| Capability | Included |
|---|---|
| Landing page | Yes |
| Direct file upload | Yes (MP4/MOV/WebM) |
| Optional YouTube URL for metadata/comments | Yes |
| 4 signal cards | Hook, Pacing, Face, Voice & CTA |
| Deterministic diagnosis + ranked fixes | Yes |
| LLM-written summary line | Yes, with template fallback |
| Audit persistence + shareable report URL | Yes |
| Processing stage tracker | Yes |
| Error states + retry | Yes |
| Abuse limits + file cleanup | Yes |

### 2.2 V2 — "Intelligence"

| Capability | Notes |
|---|---|
| **Signal 5: CTA** as its own card | Split out of Voice & CTA; verbal + visual detection |
| **Signal 6: Music energy** | BPM + RMS vs heuristic ranges |
| **Signal 7: Thumbnail** | Download via YouTube API, OCR for text overlay |
| **Signal 8: Comment sentiment** | Groq classification of top 20 comments, strict JSON |
| Category profiles + real z-scores | Built from a locally assembled benchmark corpus |
| Performance tier + "compared against N" | Only after profiles exist |
| Channel memory | Patterns at 3, trends at 5–10, health dashboard at 10+ |
| Charts | Recharts bar/line/radar |
| Batch channel audit | Analyze recent Shorts from a channel |

V2 must implement **all four remaining signals** from the original 8-signal spec. V1 deliberately ships four.

### 2.3 OUT — parking lot

XGBoost, LangGraph agent loop, Qdrant similarity, GSAP flying-card landing, auth, teams, billing, mobile app, auto-publishing, competitor monitoring.

---

## 3. Functional specification

### 3.1 Input & validation

**Accepted:** one video file per audit.

| Rule | Value |
|---|---|
| Formats | `.mp4`, `.mov`, `.webm` (MIME + extension) |
| Max size | 100 MB |
| Max duration | 180 s (Short; typical 15–90 s) |
| Min duration | 2 s |
| Orientation | Any; vertical recommended, not required |
| Audio | Optional — absence affects only the Voice & CTA card |
| YouTube URL | Optional; must match a public video; used for title/channel/stats/comments only |

Validation split:
- **API:** extension, MIME, size, URL syntax/ownership of fields.
- **Worker:** real decodability, duration, stream presence. If the file is not decodable, audit fails with `invalid_video` and the user is asked to re-upload.

**Rejected by design:** links alone, playlists, live streams, downloads.

### 3.2 Processing stages

The UI must show real stages, not a fake animation. The worker writes the current stage to the database; the client polls.

| # | Stage | What happens | Progress |
|---|---|---|---|
| 1 | `queued` | Row created, file stored | 0% |
| 2 | `fetching_source` | Worker downloads file via signed URL | 5% |
| 3 | `probing` | ffprobe validates streams/duration | 10% |
| 4 | `extracting_frames` | Hook frames + sampled frames | 20% |
| 5 | `analyzing_hook` | CLIP classification | 35% |
| 6 | `analyzing_face` | MediaPipe detection | 50% |
| 7 | `analyzing_pacing` | Scene detection + motion | 62% |
| 8 | `transcribing` | Audio extraction + Groq Whisper | 75% |
| 9 | `reading_cta` | OCR on final 5s + transcript CTA regex | 85% |
| 10 | `generating_fixes` | Rules + optional summary | 93% |
| 11 | `completed` | Result persisted | 100% |

A failed audit stops at the failing stage and records `error_code` + `error_message`. A **partial** audit is allowed: if one signal fails, that signal is marked `unavailable` and the rest still complete with `degraded: true`.

### 3.3 Signal specifications

Sampling rules, applied uniformly:
- **Hook frames:** first 3 seconds at 2 fps → 6 frames.
- **Analysis frames:** 1 fps, evenly downsampled to a maximum of 60 frames across the video.
- **CTA frames:** last 5 seconds at 1 fps → up to 5 frames.
- **Audio:** ffmpeg → 16 kHz mono MP3, 64 kbps.

| # | Card | Method | Output fields | Bands |
|---|---|---|---|---|
| 1 | **Hook style** | CLIP zero-shot over 6 hook frames, 5 labels: *face-led, product/object showcase, screen recording, text overlay, action/demo* | `label`, `confidence`, `label_scores` | `info` if confidence ≥ 0.40; `unclear` if < 0.40 |
| 2 | **Pacing** | PySceneDetect `ContentDetector(threshold=27)` over full video + Farneback optical flow on first 3s | `cuts_per_min`, `scene_count`, `avg_motion` | `issue` < 5 or > 30; `watch` 5–8 or 25–30; `good` 8–25 |
| 3 | **Face presence** | MediaPipe Face Detection on sampled frames | `face_presence_pct`, `face_in_first_3s` | `good` if face in first 3s; `info` otherwise; `issue` only when 0% face *and* no screen/text content detected |
| 4 | **Voice & CTA** | Groq Whisper `whisper-large-v3` + regex + EasyOCR on final 5s | `has_speech`, `word_count`, `speech_rate_wpm`, `question_hook`, `cta_detected`, `cta_type` (`verbal/visual/both/none`) | `issue` if no CTA; `watch` if speech < 8 words or rate < 90 wpm; else `good` |

Important corrections from the old implementation:
- **Do not** derive "screen share %" as `100 − face_pct`. That is not a measurement. Screen-share is dropped in V1.
- **Do not** describe the first 10 sampled frames as the "hook window". Hook is the first 3 seconds.
- Face presence is not inherently "good" or "bad"; it is descriptive unless combined with the absence of any visual subject.
- CTA keywords must be matched on word boundaries (`check` must not match "checking out the weather").

**Speech edge cases:**
- No audio stream → `has_speech = false`, Voice card = `info` with "No speech detected — music/visual only."
- Whisper returns < 5 words on a silent/music track → treat as no speech; never trust hallucinated lyrics.
- Language beyond English → still transcribe, but mark OCR/diagnosis as English-only in V1.

### 3.4 Diagnosis rules

Each signal produces a human-readable diagnosis from a deterministic template using only its own computed values.

Examples:

> **Pacing — 14 cuts/min.** Punchy editing, within the range most Shorts use. No change needed.

> **Voice & CTA — no CTA detected.** No spoken or on-screen call to action in the final 5 seconds. Add one sentence telling viewers what to do next.

> **Hook style — face-led (0.31 confidence).** The opening is unclear; no visual style dominated the first 3 seconds. Consider a stronger, unmistakable opening shot.

The word "unclear" is mandatory below the confidence threshold. No comparative claims ("73% of top Shorts…") in V1, because no benchmark exists.

### 3.5 Fix ranking

Fixes are generated deterministically from signals with `band ∈ {issue, watch}`.

| Rule | Value |
|---|---|
| Impact weight | CTA 3, Hook 3, Pacing 2, Face 1 |
| Severity | `issue` = 2, `watch` = 1 |
| Priority score | weight × severity |
| Output | Top 4 fixes, ties broken by signal order |
| Fix shape | `{rank, signal, action, why, impact}` |

Each `why` must reference the detected value. The fix copy is generated from a template; Groq may **rewrite phrasing only**, never numbers. If Groq fails or returns invalid JSON, templates are used and the audit still completes.

### 3.6 Report contents

1. **Header:** thumbnail (if URL provided), title, channel, duration, published date.
2. **Stats:** views, likes, comments (only when URL metadata exists; otherwise hidden).
3. **Method line:** "Analyzed from 4 creative signals. V1 uses general Shorts heuristics — no category benchmark yet." This line is required.
4. **Signal cards (4):** detected value, band indicator, one-line diagnosis, recommendation.
5. **Fix priority table:** up to 4 rows — Fix, Action, Why, Impact.
6. **Summary:** one sentence, LLM-polished with template fallback.
7. **Footer actions:** analyze another, copy link, transcript excerpt (collapsed).

No performance tier badge in V1. No "compared against N Shorts" line until real profiles exist.

### 3.7 Shareability & history

- Every audit gets an unguessable UUID and a stable URL `/audit/{id}`.
- Audits are viewable by anyone with the link (capability URL).
- Audit pages are `noindex, nofollow`.
- V1 does not list recent audits publicly. The landing page shows 2–3 **seeded demo audits** clearly labeled "sample".
- No account required to view or create.

---

## 4. UX specification

### 4.1 Routes

| Route | Purpose |
|---|---|
| `/` | Landing: value proposition, 3-step how-it-works, sample report link, CTA to `/audit` |
| `/audit` | Upload screen: dropzone, optional URL field, limits, start button |
| `/audit/{id}` | Processing → report (same route, state-driven) |
| `/privacy` | Short plain-language privacy note |
| `*` | Not found |

### 4.2 Screen specs

**Landing**
- Dark, editorial, high contrast. One headline, one subhead, one CTA.
- Sections: hero → problem (3 concise cards) → how it works (3 steps) → sample signal card → footer.
- No GSAP dependency required; CSS/in-view reveals are enough. Motion must respect `prefers-reduced-motion`.

**Upload**
- Drag-and-drop + file picker; shows filename, size, duration when known.
- Optional "YouTube URL (for title and stats)" field.
- Inline validation messages; button disabled until a valid file is selected.
- Copy: "We analyze the file. We never download from YouTube."

**Processing**
- Stage stepper with the 11 stages, current stage highlighted, completed stages checked.
- Elapsed timer. Reassurance copy after 45s ("Still analyzing — first run can take a couple of minutes").
- Cancel is not supported in V1; navigating away is allowed and the audit continues.
- Poll every 2s with backoff to 5s; stop after 10 minutes and show timeout guidance.

**Report**
- Header block, method line, 4 signal cards in a responsive grid.
- Cards animate in with a short stagger; numbers count up once (Framer Motion).
- Fix table collapses to cards on mobile.
- Degraded audits show a neutral banner: "1 signal couldn't be analyzed."
- Failure state: clear reason + "Try another file"; no stack traces.

### 4.3 Error catalog (user-facing)

| Code | Message | Action |
|---|---|---|
| `unsupported_file` | "That file type isn't supported. Upload MP4, MOV, or WebM." | Retry |
| `file_too_large` | "Videos must be under 100 MB." | Retry |
| `video_too_long` | "This audit supports Shorts up to 3 minutes." | Retry |
| `invalid_video` | "We couldn't read this video. Try re-exporting it as MP4." | Retry |
| `no_video_stream` | "This file has no video track." | Retry |
| `invalid_url` | "That doesn't look like a public YouTube video link." | Edit URL |
| `worker_failed` | "Analysis failed. This is on us — please try again." | Retry |
| `timeout` | "This took too long. Try a shorter clip." | Retry |

### 4.4 Accessibility
- WCAG AA contrast; visible focus states; all controls keyboard reachable.
- Signal bands must not rely on color alone (icon + label).
- Motion respects reduced-motion; no auto-playing media.
- Responsive from 390 px up.

---

## 5. Technical design

### 5.1 Architecture decision

**Keep a separated frontend and backend, in one monorepo, with a serverless worker.**

Rationale:
- The ML stack is Python; the UI is React. Mixing them in one runtime adds a proxy hop for no benefit.
- Deploy targets are naturally separate: Vercel (static/edge), Render (API), Modal (compute), Supabase (data).
- The API must stay lightweight and always-on-ish; ML dependencies must stay out of it (the existing `requirements.txt` policy is correct).
- A single OpenAPI schema is the contract between the two, with generated TypeScript types to prevent drift.

Rejected alternatives:
- *Next.js + Python worker only:* the worker can't serve the API, and long-running work still needs a queue.
- *Everything on Modal:* poor fit for a public HTTP API and CORS; cold starts on every request.

### 5.2 Components

```
Browser (React SPA)
   │  HTTPS
   ▼
API — FastAPI on Render
   ├─ validates upload, streams to Supabase Storage
   ├─ creates audit row, spawns Modal job
   ├─ serves audit status/result
   └─ health reflects real dependency state
   │
   ├──► Supabase Postgres  (audits)
   ├──► Supabase Storage   (private bucket, signed URLs)
   └──► Modal              (spawn, async)
             │
             └─ one container: ffprobe → frames → CLIP → MediaPipe → scenes
                → Whisper (Groq HTTP) → OCR → rules → summary
                → writes stages + result to Postgres
```

**Why async:** a cold Modal container plus ML can exceed Render's request timeout. The API must return `202` immediately and the client must poll.

### 5.3 Repo layout

Replace the current `viora-backend / viora-modal / viora-frontend` layout. The existing code is small enough that a one-time move is cheaper than living with the old structure.

```
viora/
├── apps/
│   ├── api/                      # FastAPI (Render)
│   │   ├── app/
│   │   │   ├── main.py
│   │   │   ├── api/routes.py
│   │   │   ├── core/config.py
│   │   │   ├── core/supabase.py
│   │   │   ├── services/youtube.py
│   │   │   ├── services/modal_runner.py
│   │   │   └── models/schemas.py
│   │   ├── tests/
│   │   └── requirements.txt
│   └── web/                      # React + Vite + TS (Vercel)
│       ├── src/
│       │   ├── pages/{Landing,Upload,Audit,Privacy}.tsx
│       │   ├── components/
│       │   ├── lib/api.ts
│       │   └── types/api.d.ts    # generated from OpenAPI
│       └── package.json
├── services/
│   └── worker/pipeline.py        # Modal app
├── supabase/migrations/          # SQL, versioned
├── tools/                        # benchmark + seed scripts (V2)
├── docs/
│   ├── PRD.md
│   └── knowledge-transfer.md
└── .github/workflows/ci.yml
```

### 5.4 Data model

V1 uses one table. RLS **ON** with no public policies; only the API's service role and the worker reach it. This replaces the KT's "RLS OFF" decision.

```sql
create table audits (
  id                uuid primary key default gen_random_uuid(),
  status            text not null default 'queued'
                    check (status in ('queued','processing','completed','failed')),
  stage             text not null default 'queued',
  source            text not null default 'upload',

  -- optional YouTube metadata
  video_id          text,
  channel_id        text,
  title             text,
  channel_title     text,
  thumbnail_url     text,
  duration_sec      numeric,
  view_count        bigint,
  like_count        bigint,
  comment_count     bigint,
  published_at      timestamptz,

  category          text not null default 'general',
  storage_path      text,

  signals           jsonb,          -- array of signal objects
  fixes             jsonb,          -- array of fix objects
  summary           text,
  degraded          boolean not null default false,

  pipeline_version  text not null,
  error_code        text,
  error_message     text,

  created_at        timestamptz not null default now(),
  started_at        timestamptz,
  completed_at      timestamptz
);

create index audits_status_created_idx on audits (status, created_at desc);
create index audits_channel_idx on audits (channel_id);
```

Migration also creates the private bucket `viora-videos` and documents the 7-day cleanup policy. No `channels`, `features`, `sentiment`, `transcripts`, or `category_profiles` tables in V1 — they arrive with V2, when they are actually used.

### 5.5 API contract

Base: `/api/v1`

| Method | Path | Purpose | Response |
|---|---|---|---|
| `GET` | `/health` | Real dependency check | `200` all ok; `503` if Postgres or storage unreachable |
| `POST` | `/audits` | Create audit | `202` `{audit_id, status, poll_url}` |
| `GET` | `/audits/{id}` | Poll status/result | `200` audit object; `404` unknown |
| `GET` | `/version` | Build/pipeline version | `200` |

**`POST /audits`** — `multipart/form-data`
- `file` (required)
- `youtube_url` (optional)

Server behavior:
1. Validate extension/MIME/size.
2. If URL present, fetch metadata + comments and store header fields. URL failure does not block the audit (it degrades to file-only).
3. Stream the upload to `uploads/{audit_id}/source.{ext}` (no full read into memory).
4. Insert row `status=queued`.
5. `run_pipeline.spawn(audit_id, signed_url)`.
6. Return `202` immediately.

**Audit object (abridged):**

```json
{
  "id": "9f1c...",
  "status": "completed",
  "stage": "completed",
  "degraded": false,
  "created_at": "…",
  "completed_at": "…",
  "header": {
    "title": "…",
    "channel_title": "…",
    "thumbnail_url": "…",
    "duration_sec": 48,
    "view_count": 157282,
    "like_count": 6969,
    "comment_count": 407,
    "published_at": "…"
  },
  "signals": [
    {
      "key": "pacing",
      "label": "Pacing",
      "value": 14.2,
      "unit": "cuts/min",
      "detected": "14 cuts per minute",
      "band": "good",
      "confidence": 0.92,
      "diagnosis": "Punchy editing, within the range most Shorts use.",
      "recommendation": null
    }
  ],
  "fixes": [
    {
      "rank": 1,
      "signal": "cta",
      "action": "Add a spoken CTA in the final 5 seconds.",
      "why": "No CTA was detected in the transcript or on-screen text.",
      "impact": "high"
    }
  ],
  "summary": "Strong pacing; the missing call to action is the clearest fix.",
  "method": "heuristic_v1"
}
```

**Rules:** no field is silently null for a completed audit; unavailable signals appear with `band: "unavailable"` and a reason. `fixes` always has at least 1 and at most 4 items.

### 5.6 Worker specification

- **One Modal function** owns the whole job. This eliminates the broken cross-container `/tmp` handoff from the old pipeline.
- Image: Debian slim, Python 3.11, ffmpeg, `opencv-python-headless`, `scenedetect[opencv]`, `mediapipe`, `easyocr`, `torch` **CPU wheels only**, `transformers`, `numpy`, `pillow`, `requests`, `supabase`, `groq`.
- Model weights for CLIP and EasyOCR are **baked into the image** at build time. No runtime downloads.
- Remove `openai-whisper` entirely (dead dependency; Groq handles transcription).
- Resources: 4 GB memory, 2 CPU, timeout 900 s.
- Secrets: attach `modal.Secret.from_name("viora-secrets")` at the **app** level. Contents: `GROQ_API_KEY`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`.
- Input: `audit_id`, `signed_url` (15-minute TTL), optional metadata.
- Output: writes `stage`, `status`, `signals`, `fixes`, `summary`, `error_*` to `audits`. Returns nothing.
- Every stage transition is a DB update, wrapped so a single failed signal does not fail the audit.
- A scheduled cleanup function deletes audits and storage objects older than 7 days.

Pseudocode:

```
def run(audit_id, signed_url):
    try:
        stage('fetching_source'); path = download(signed_url)
        stage('probing'); info = ffprobe(path); validate(info)
        stage('extracting_frames'); frames = sample(path)
        stage('analyzing_hook'); hook = clip_hook(frames.hook)
        stage('analyzing_face'); face = mediapipe(frames.all)
        stage('analyzing_pacing'); pace = scenes(path) + flow(path)
        stage('transcribing'); speech = whisper_groq(path)
        stage('reading_cta'); cta = ocr_last5s(frames.tail) + regex(speech)
        stage('generating_fixes')
        signals = score(hook, pace, face, speech, cta)
        fixes = rank(signals)
        summary = llm_summary(signals) or template_summary(signals)
        save_completed(...)
    except KnownError as e:
        save_failed(e.code, e.message)
    except Exception:
        save_failed('worker_failed', 'unexpected')
    finally:
        delete_local_files(path)
```

### 5.7 Frontend stack

| Concern | Choice |
|---|---|
| Framework | React + Vite + TypeScript |
| Styling | Tailwind CSS |
| Routing | React Router |
| Data | TanStack Query (polling, caching) |
| Motion | Framer Motion (reduced-motion aware) |
| Charts | Recharts — V2 only |
| Types | Generated from the API's OpenAPI schema |
| Deployment | Vercel, SPA rewrite to `index.html` |

Do not ship GSAP in V1. The landing page is static content with CSS transitions; this removes a dependency and a class of bugs.

### 5.8 Configuration

**Render (API)**
```
APP_ENV
CORS_ORIGINS
YOUTUBE_API_KEY
SUPABASE_URL
SUPABASE_SERVICE_ROLE_KEY
MODAL_TOKEN_ID
MODAL_TOKEN_SECRET
```

**Vercel (web)**
```
VITE_API_BASE_URL
```

**Modal**
```
viora-secrets: GROQ_API_KEY, SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY
```

Requirements:
- `.env.example` must be populated and match `config.py` exactly.
- Settings must fail fast at startup with a readable message when a required key is missing.
- The current `SUPABASE_ANON_KEY` requirement is removed from the API (it is never used).

### 5.9 Limits, security, privacy

| Concern | Decision |
|---|---|
| Upload auth | None; rate limit 5 audits/hour/IP (in-memory acceptable for a single instance, documented as a limitation) |
| Audit access | UUID capability URL; unguessable; no listing endpoint |
| Storage | Private bucket; Modal receives signed URLs only; no public objects |
| Injection | Filenames sanitized; paths built from server-generated UUIDs only |
| DoS | 100 MB cap, 180 s cap, 5/hour/IP, worker timeout |
| Secrets | Never in the repo; separate secrets per platform |
| Retention | Uploads and audit rows deleted after 7 days by scheduled job |
| Indexing | `noindex` on audit pages; no personal data collected |
| Legal | No downloading; users upload content they have rights to; plain-language privacy page |

### 5.10 Observability

- Structured JSON logs from API and worker: `audit_id`, `stage`, `duration_ms`, `outcome`.
- Log every failed audit with its error code; never log transcripts or file contents.
- `/health` returns `503` when Postgres or storage is unreachable — no more green-but-dead.
- A lightweight metrics view (Supabase query or dashboard) tracks: audits/day, completion rate, p50/p95 duration, failure codes.

---

## 6. Quality

### 6.1 Testing

| Layer | Tests |
|---|---|
| API unit | URL parsing, duration parsing, validation rules, stage mapping, error mapping |
| Rules unit | Every diagnosis template and fix ranking case, including ties and unavailable signals |
| Worker integration | One 10s fixture video run on Modal; asserts all 4 signals and persistence (manual/CI-optional, behind a flag) |
| API integration | `POST /audits` with mocked storage + Modal; `GET` transitions; `503` health |
| Frontend | Component tests for signal card states and error states; one Playwright smoke: upload fixture → report |
| Contract | CI regenerates TS types and fails on diff |

Minimum bar: backend rule coverage ≥ 80%; no merge with failing tests.

### 6.2 Performance budgets

- Upload → `202` under 1s (excluding network).
- Warm audit p50 ≤ 90s; cold ≤ 240s.
- Report first render < 2s on a mid-range phone.
- Frontend JS < 250 KB gzipped for the audit route.

### 6.3 Definition of done (global)

An audit is "done" only when all of the following hold:
1. Live URL works from a clean browser.
2. A real 30–60s Short completes with 4 signals and 1–4 fixes.
3. Degraded and failed paths are demonstrably handled.
4. Data is persisted and the report survives a refresh.
5. Mobile layout verified at 390 px.
6. Logs show the full stage trail for the audit.
7. No fabricated numbers anywhere in the copy.
8. Code is committed, pushed, and deployed — not sitting in the working tree.

---

## 7. Delivery plan (milestone-gated, no dates)

| Milestone | Deliverable | Gate to pass |
|---|---|---|
| **M0 — Clean baseline** | Restructure repo, delete dead code/deps, populate env templates, truthful health, CI green | Fresh clone boots locally; live API reflects real dependency state; old downloader code gone |
| **M1 — Signal engine proof** | Worker computes 4 signals for 3 fixture videos, in one container | JSON output is stable across runs; rule tests pass; no cross-container paths |
| **M2 — Async pipeline** | `POST /audits`, `GET /audits/{id}`, stages, failures, signed URLs, cleanup job | Upload returns 202; result appears in DB; failed file produces a clean error; storage object deleted after retention |
| **M3 — Report UI** | Upload, processing stepper, report, error states, mobile | Stranger can go from landing to report without instructions |
| **M4 — Public demo** | Render + Vercel + Supabase + Modal live; 2–3 seeded sample audits; share links | Full flow works on production URLs from a different device |
| **M5 — Hardening & docs** | Rate limits, 20-file soak test, README with architecture + screenshots, rewritten KT, demo script | No failures in soak; all known issues closed or documented |

Sequencing rule: M1 and M2 are strictly sequential. M3 may start against mocked fixtures once the API contract is frozen. No milestone may start while a previous gate is red.

**Working rules (non-negotiable):**
- Commit and push at least once per working session.
- No uncommitted work survives the day.
- One milestone active at a time; everything else lives in the parking lot.
- A checkpoint is complete only with a live artifact, not "written".
- Any external blocker gets one day, then a different approach.

---

## 8. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Modal cold start exceeds patience | Demo feels broken | Real stage UI, p95 budget, optional warm container only during demo |
| Model image too large / slow build | Slow deploys, timeouts | CPU torch, baked weights, no Whisper, pinned versions |
| Whisper hallucinates on music-only clips | Wrong transcript/fixes | Word-count threshold, no-speech handling, mark unavailable |
| CLIP label is weak on stylized content | Misleading hook card | Confidence threshold → "unclear"; show all label scores |
| OCR misses stylized text | False "no CTA" | Combine visual OCR with transcript regex; CTA is "detected" if either channel fires |
| Supabase outage or bad env | Total failure | Fail-fast config, truthful health, documented recovery |
| Abuse on free tiers | Cost/quotas | Size/duration caps, rate limit, retention cleanup |
| Fabricated benchmark claims | Credibility | V1 has no benchmark claims; copy rule enforced in tests/review |
| Scope creep back to 8 signals/benchmarks | Another stall | This PRD's V2 section is the only valid backlog; V1 gate must be green first |
| Upload-only limits input | Fewer test videos | Creators have source files; YouTube Studio export instructions on the upload page |

---

## 9. Open questions

1. **Domain/brand:** is `viora.app` available, or should the demo live on a Vercel subdomain?
2. **Demo content:** use your own channel's Shorts and/or public creators with permission?
3. **Retention:** is 7 days right, or should it be 24 hours for privacy?
4. **Analytics:** privacy-friendly page analytics (Plausible/Umami) or none for V1?
5. **Category select:** hide in V1 (recommended) or expose a disabled "coming soon" selector?

---

## 10. V2 roadmap (locked backlog)

1. **Signal 5 — CTA card**: split from Voice & CTA; verbal + visual separately scored.
2. **Signal 6 — Music energy**: BPM + RMS with honest ranges.
3. **Signal 7 — Thumbnail**: YouTube thumbnail + OCR text-overlay detection.
4. **Signal 8 — Comment sentiment**: top 20 comments, strict JSON classification, aggregate only.
5. **Benchmark corpus**: one-time local collection, category profiles (`mean`, `std`), z-score deviation, performance tier, "compared against N".
6. **Progressive memory**: 3/5/10 unlocks, metadata seeding, channel patterns, trends, radar dashboard.
7. **Batch channel audit**: analyze a channel's recent Shorts in one request.
8. **Similarity**: nearest-neighbor top performers (Qdrant or pgvector).
9. **Model layer**: only after ≥ 500 audited videos, consider XGBoost.
10. **Accounts**: optional magic-link identity, saved history, private audits.

V2 is not started until M5 is green.

---

## Appendix A — Rule tables

**Pacing bands**

| cuts/min | Band | Copy direction |
|---|---|---|
| < 5 | issue | "Slow for a Short — consider tighter cuts." |
| 5–8 | watch | "On the slower side." |
| 8–25 | good | "Punchy, within typical Shorts range." |
| 25–30 | watch | "Very fast — check that it stays readable." |
| > 30 | issue | "Cut rate is frantic; viewers may lose the thread." |

**Speech**

| Condition | Band |
|---|---|
| No audio / < 5 words | info — "No speech detected." |
| 5–7 words | watch |
| ≥ 8 words and 90–220 wpm | good |
| < 90 wpm | watch |
| > 220 wpm | watch |

**CTA:** `none` → issue (highest priority). `verbal`/`visual`/`both` → good.

**Hook confidence:** ≥ 0.40 → info with label. < 0.40 → "unclear" with top two labels listed.

## Appendix B — Summary prompt contract

```
You write one sentence summarizing a YouTube Shorts creative audit.
Use ONLY the facts in the JSON. Do not invent statistics, benchmarks,
percentages, or comparisons. Do not mention categories.
Return JSON: {"summary": "..."} and nothing else.

facts: {signals, fixes}
```

If the response is not valid JSON, is empty, or contains a digit not present in `facts`, discard it and use the template summary.
