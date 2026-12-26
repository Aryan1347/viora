# VIORA — Knowledge Transfer
### Single Source of Truth · YouTube Shorts Creative Audit System
Built by Aryan Vithal Gawade · Last updated: December 2026

---

## 1. Origin & Idea

### How it started
Originally designed as an interview submission for a marketing company that wanted to automate Instagram Reel stats + AI improvement suggestions. The company never responded. Aryan decided to build it as a personal portfolio project instead.

Pivoted from Instagram to **YouTube Shorts** due to API access friction on Instagram's side. Target user is a **creator-first individual channel**, not a brand or agency.

### The problem
YouTube Studio gives creators numbers — views, watch time, CTR, retention — but zero creative diagnosis. You know a Short underperformed. You don't know *why*. Third-party tools like VidIQ and TubeBuddy focus on SEO and keyword optimization. None of them touch the actual video content.

Creators guess what to fix instead of knowing.

### What VIORA does
Analyzes the **creative content** of any public YouTube Short, compares it against **category-specific benchmarks** built from high-performing Shorts, and returns a **per-signal visual diagnosis** with a ranked list of fixes.

No login. No OAuth. Paste a URL (+ upload the file — see architecture pivot). Get a full audit.

Intelligence compounds per channel over time. The more Shorts analyzed on a channel, the deeper the insights.

### Tagline
> *"Your Journey to Viral"*

### Gap it fills

| Tool | What it gives | What's missing |
|------|--------------|----------------|
| YouTube Studio | Views, watch time, CTR, retention | No creative diagnosis |
| VidIQ | SEO score, keyword suggestions | Nothing about video content |
| TubeBuddy | Tag optimization, A/B thumbnails | No signal-level analysis |
| **VIORA** | **8 creative signals, deviation scores, ranked fixes** | — |

---

## 2. Original Architecture Design (6 Layers)

This was the interview-level architecture design that the project is built from.

| Layer | Name | What it does |
|-------|------|-------------|
| 1 | **Ingestion** | YouTube Data API v3 + youtube-transcript-api |
| 2 | **Multimodal extraction** | CLIP, OpenCV frame-diff, Whisper, EasyOCR, MediaPipe |
| 3 | **Category normalization** | Z-score deviation vs category high-performer profiles, monthly refit, 3-phase brand bootstrap |
| 4 | **XGBoost** | 57-column feature matrix, target = category-relative percentile rank |
| 5 | **Prediction + explanation** | ChromaDB nearest-neighbor diff |
| 6 | **Agentic loop (LangGraph)** | Monitor → Analyze → Reason → Act → Learn |

> **Note on current scope:** Phase 1 implements Layers 1–3 and the diagnostic output. XGBoost (Layer 4) and LangGraph agentic loop (Layer 6) are Phase 2+ scope. ChromaDB is replaced by Qdrant Cloud in the current stack.

---

## 3. The 8 Signals

VIORA analyzes exactly 8 creative signals per Short. Each returns a detected value, a deviation score (σ from category norm), and a one-line diagnosis.

| # | Signal | How detected | What it tells you |
|---|--------|-------------|-------------------|
| 1 | **Hook style** | CLIP visual classification on first 10 frames | Face-led vs product showcase vs screen recording vs text overlay vs action/demo |
| 2 | **Pacing** | PySceneDetect cut count + OpenCV optical flow | Cuts per minute vs category norm + motion score |
| 3 | **Face signal** | MediaPipe face detection per frame | Face presence %, screen share %, face in first 3s |
| 4 | **Speech & voiceover** | Groq Whisper transcription | Voiceover present, question hook, speech type |
| 5 | **CTA detection** | EasyOCR on last 3 frames | CTA keyword present in final 5 seconds |
| 6 | **Music energy** | librosa BPM + RMS energy | BPM and energy level vs category norm |
| 7 | **Thumbnail** | YouTube Data API thumbnail + EasyOCR | Text overlay present (yes/no) |
| 8 | **Comment sentiment** | Groq LLM classification on top 20 comments | Positive %, negative %, question %, suggestion % |

Scoring: each signal is a deviation from the category mean (σ). Negative σ = below norm. Positive σ = above norm. Fix priority list is ranked by deviation magnitude × category impact weight.

### Example signal card output (from spec)
```
CTA detection   −2.3σ
Detected: No CTA detected   Norm: 89% include CTA
Highest impact fix — add verbal CTA in final 5 seconds

Hook style   −1.8σ
Detected: Product showcase   Norm: Face-led 73%
Switch to face-led hook — top Tutorial Shorts open on a face 73% of the time

Pacing   +2.1σ
Detected: 12 cuts/min   Norm: 7 cuts/min
71% faster than category expects — slow cut rate in first 15s
```

---

## 4. Category Normalization

Category profiles are stored in Supabase (`category_profiles` table). Each profile holds `mean` and `std` per signal per category (e.g. Tutorial, Cooking, Finance, Gaming).

Deviation score formula: `σ = (detected_value - category_mean) / category_std`

Profiles are updated monthly as more Shorts are analyzed. First video analyzed uses existing category profiles — no history needed for a cold start.

Performance tier badge:
- **Top performer** = top 25% in category
- **Mid tier** = average for category
- **Underperformer** = bottom 25% in category

---

## 5. User Flow — All 4 Screens

### Screen 1 — URL Input
- Centered URL bar, no sign-up prompt
- Recently analyzed Shorts shown as channel name pills (social proof)
- Channel identity = channel ID extracted from pasted URL, no user account needed

### Screen 2 — Processing Pipeline
- GSAP animated — each step lights up sequentially as it completes
- Makes the 30–60s wait feel like progress
- Steps displayed:
  1. Fetching video metadata (YouTube Data API v3)
  2. Extracting frames (video download + frame sampling)
  3. Analyzing visuals (CLIP) — hook style, production quality, content category
  4. Transcribing speech (Whisper via Groq) — speech type, voiceover detection
  5. Scoring pacing (PySceneDetect + OpenCV optical flow)
  6. Detecting face signals (MediaPipe) — presence, screen share %, first 3s
  7. Reading on-screen text (EasyOCR) — CTA detection, hook text
  8. Analyzing music energy (librosa) — BPM, RMS energy
  9. Processing comments — top 20, sentiment classification
  10. Generating creative brief (Groq LLM) — ranked fix list

### Screen 3 — Audit Report
- **Header block:** thumbnail preview + title + channel name + category + duration + published date
- **3 stat pills:** views / likes / comments
- **Performance tier badge:** Top performer / Mid tier / Underperformer
- **Context line:** e.g. "Compared against 1,204 high-performing Tutorial Shorts"
- **8 signal cards:** each shows detected value · animated deviation bar · one-line diagnosis
- **Fix priority table:**

| Fix | Action | Why | Impact |
|-----|--------|-----|--------|
| #1 | Add verbal CTA — final 5s | 89% of top Tutorial Shorts include this | High |
| #2 | Switch hook to face-led (first 3s) | Category norm is 73% face-led | High |
| #3 | Slow cut rate to 7–8 cuts/min | Currently 12/min — 71% faster than category expects | Medium |
| #4 | Add bold text overlay to thumbnail | Top Tutorial thumbnails include text 78% of the time | Medium |

### Screen 4 — Channel Intelligence (Progressive Unlock)
All 4 blocks visible from first video. Locked ones show progress bar + "Analyze N more Shorts to unlock". Framer Motion blur-dissolve animation on unlock.

| Block | Unlocks at | What it shows |
|-------|-----------|---------------|
| Channel patterns | 5 Shorts | Hook type bar chart vs avg engagement · face correlation stat · best Short card (thumbnail + tier badge + top signal) |
| Performance trends | 10 Shorts | Engagement score over time (line chart, x=publish date, y=score) · sparklines per signal showing drift · category consistency pie |
| Channel health dashboard | 20 Shorts | Radar/spider chart: 8 signals vs category norm · top 3 strengths (green) / top 3 weaknesses (red) · personalized next Short brief using `α × channel_mean + (1-α) × category_mean` |

---

## 6. Progressive Memory — Detailed Logic

| Videos analyzed | What's available |
|----------------|-----------------|
| 1 | Full audit using category profiles only. No channel history yet. |
| 5+ | Channel Patterns unlocks — hook style performance correlation, face presence impact, best vs worst hook type on this channel |
| 10+ | Performance Trends unlocks — engagement score over time, per-signal drift sparklines, category scatter |
| 20+ | Channel Health Dashboard unlocks — full radar chart, top 3 strengths/weaknesses, personalized next Short brief |

Memory is per channel ID, not per user. Anyone who analyzes a Short from channel X can see that channel's accumulated intelligence.

---

## 7. Frontend Structure & Animations

Single React app on Vercel. Two routes.

| Route | What it is | Built with |
|-------|-----------|-----------|
| `viora.app/` | Landing page — hero, pain-point flash cards, how-it-works, CTA | Lovable/v0 export + GSAP |
| `viora.app/app` | Audit tool — URL input, processing pipeline, report, channel dashboard | React + Framer Motion + Recharts |

### Landing page design intent
- Dark, bold typography — socialsizzle.net vibe
- GSAP horizontal flying flash cards showing creator pain points
- Animated stats (stat counters)
- 3-step how-it-works section
- CTA scrolls/wipes to /app

### Animation library breakdown

| Library | Where | What it animates |
|---------|-------|-----------------|
| GSAP | Landing page | Flying pain-point cards, scroll-triggered reveals, stat counters, wipe transition to /app |
| Framer Motion | Audit tool (/app) | Signal card staggered reveals, score bar animations, threshold unlock blur-dissolve, page route transitions |
| Recharts | Channel dashboard | Animated line chart, bar chart, radar/spider chart, sparklines |

---

## 8. Full Technical Stack

| Layer | Service | Purpose | Cost |
|-------|---------|---------|------|
| Frontend | React + Vite on Vercel | URL input, pipeline UI, report, channel dashboard | Free |
| Orchestration | FastAPI on Render | API routing, YouTube API calls, file handling, Modal trigger | Free |
| Heavy compute | Modal.com | CLIP, OpenCV, PySceneDetect, librosa, MediaPipe, EasyOCR | Free (30 GB-hr/mo) |
| Speech | Groq API — Whisper large-v3 | Audio transcription | Free |
| LLM brief | Groq API — Llama 3.1 70B Versatile | Ranked fix generation | Free |
| Database | Supabase (PostgreSQL) | Channel profiles, video features, sentiment, category profiles | Free (500MB) |
| File storage | Supabase Storage | Uploaded video files | Free |
| Vector search | Qdrant Cloud | CLIP embeddings + similarity search | Free (1GB) |
| CLIP fallback | HuggingFace Inference API | CLIP if Modal unavailable | Free |
| Video metadata | YouTube Data API v3 | Video stats, comments | Free (10k units/day — videos.list costs 1 unit) |

**Zero paid services. Entire system runs on free tiers.**

---

## 9. Data Model (Supabase)

No user login. Channel ID from pasted URL is the primary key for all progressive memory. Data is accessible to anyone who analyzes that channel's content.

```sql
channels
  channel_id, subscriber_count, total_videos, category,
  first_seen, shorts_analyzed_count

videos
  video_id, channel_id, analyzed_at, category, duration,
  title, performance_tier, engagement_score

features
  video_id, deviation_scores (jsonb), raw_features (jsonb)

sentiment
  video_id, positive_pct, negative_pct, question_pct, suggestion_pct

transcripts
  video_id, transcript (text)

category_profiles
  category, feature, mean, std, updated_at
```

RLS is OFF — public read by design, no user auth.

---

## 10. Repo Structure

```
viora/                            ← GitHub monorepo (repo: Aryan1347/viora)
├── viora-backend/                ← FastAPI on Render (LIVE)
│   ├── app/
│   │   ├── main.py
│   │   ├── api/routes.py         ← /health, /analyze/youtube, /analyze/upload
│   │   ├── core/config.py
│   │   ├── core/supabase.py      ← get_supabase(), upload_video()
│   │   ├── core/qdrant.py
│   │   ├── models/schemas.py
│   │   └── services/youtube.py
│   └── requirements.txt          ← pinless, lightweight only — NO ML deps here
├── viora-modal/                  ← Modal.com serverless pipeline
│   └── pipeline.py               ← Steps 4–11 (fully written, needs deploy + test)
└── viora-frontend/               ← React + Vite (empty — not started)
```

**requirements.txt policy:** Backend (Render) is pinless and contains no ML/heavy libs. All heavy deps (CLIP, librosa, MediaPipe, EasyOCR, etc.) are isolated to `viora-modal/` image definition inside `pipeline.py`.

---

## 11. Backend Routes

Base URL: `https://viora-2.onrender.com`

| Method | Route | Status | What it does |
|--------|-------|--------|-------------|
| GET | `/api/v1/health` | ✅ LIVE | Pings Supabase + Qdrant, returns status JSON |
| POST | `/api/v1/analyze/youtube` | ✅ LIVE | Fetches metadata + top 20 comments via YouTube Data API v3 |
| POST | `/api/v1/analyze/upload` | ✅ Built — needs deploy | Accepts `youtube_url` (Form) + `video` (UploadFile), stores to Supabase, triggers Modal stub |
| GET | `/api/v1/test-download` | ❌ DELETE THIS | Leftover test route — must be removed before next deploy |

---

## 12. Modal Pipeline — Step by Step

File: `viora-modal/pipeline.py`

Each step is a separate `@app.function`. The orchestrator `run_pipeline` calls them all sequentially.

```
run_pipeline(video_path, video_id, category)
│
├── extract_frames()       Step 4  — OpenCV, 1 frame every 2s → list of jpg paths
├── analyze_clip()         Step 5  — CLIP (openai/clip-vit-base-patch32) on first 10 frames
│                                    → hook_style + label_scores dict
├── transcribe()           Step 6  — ffmpeg extracts audio → Groq Whisper large-v3
│                                    → transcript, has_voiceover, speech_type, is_question_hook
├── analyze_pacing()       Step 7  — PySceneDetect (ContentDetector threshold=27) → cuts/min
│                                    + OpenCV optical flow on first 90 frames → avg_motion score
├── analyze_face()         Step 8  — MediaPipe FaceDetection per frame
│                                    → face_presence_pct, screen_share_pct, face_in_first_3s
├── analyze_text()         Step 9  — EasyOCR on all frames
│                                    → cta_detected (last 3 frames), hook_text (first frame)
├── analyze_music()        Step 10 — ffmpeg → wav → librosa
│                                    → bpm, rms_energy
└── generate_brief()       Step 11 — Groq Llama 3.1 70B Versatile
                                     → ranked fixes JSON [{rank, action, why, impact}]
                                     + summary string
```

### Modal image definition
```python
modal.Image.debian_slim(python_version="3.11")
  .apt_install("ffmpeg", "libgl1", "libglib2.0-0")
  .pip_install(
      "opencv-python-headless>=4.9.0",
      "scenedetect[opencv]",
      "mediapipe>=0.10.0",
      "easyocr>=1.7.0",
      "librosa>=0.10.0",
      "soundfile",
      "requests",
      "supabase",
      "groq",
      "Pillow",
      "numpy",
      "torch",
      "transformers",   # CLIP
  )
```

### Modal config
- Workspace: `gawadearyan2`
- App name: `viora-pipeline`
- Auth: `modal token new` via CLI → stored in `~/.modal.toml`
- Plan: Modal Starter with $30 credits
- Secret name: `viora-secrets` → contains `GROQ_API_KEY`
- App line: `app = modal.App("viora-pipeline", image=image, secrets=[modal.Secret.from_name("viora-secrets")])`
- Deploy command: `modal deploy viora-modal/pipeline.py`

---

## 13. Architecture Pivot — Why Users Upload the File

**Original plan:** Server-side video download via yt-dlp.

**What happened:** YouTube's bot detection blocked every server and proxy approach tried.

| Method | Result |
|--------|--------|
| Modal IPs bare | ❌ Blocked |
| Render IPs bare | ❌ Blocked |
| Webshare datacenter proxies | ❌ Blocked |
| Browser cookies | ❌ OAuth errored |
| Piped API (4 instances) | ❌ All down |
| ScraperAPI proxy | ❌ SSL failure |
| bgutil-ytdlp-pot-provider | ❌ Not a CLI tool |
| yt-dlp-youtube-oauth2 plugin | ❌ Google revoked client ID |
| Cobalt API (co.wuk.sh) | ❌ Domain down |
| Cobalt API (api.cobalt.tools) | ❌ Requires JWT auth |
| Local machine | ✅ Works perfectly |

**Decision:** User downloads the video themselves. VIORA shows a "Download your Short" button that opens vidssave.com. User downloads, uploads back to VIORA. Full pipeline runs on the uploaded file.

**Revised flow:**
```
1. User pastes Short URL
      → VIORA fetches metadata via YouTube Data API ✅
2. VIORA shows step guide
      → "Download your Short" button → opens vidssave.com
3. User uploads downloaded file back to VIORA
      → POST /api/v1/analyze/upload (youtube_url + UploadFile)
4. File stored to Supabase Storage bucket: viora-videos
5. Modal pipeline triggered → run_pipeline.remote()
6. Full audit result returned → rendered as report
```

---

## 14. Environment Variables

### Render (viora-backend) — all 7 set in dashboard
```
YOUTUBE_API_KEY
SUPABASE_URL
SUPABASE_SERVICE_ROLE_KEY
QDRANT_URL
QDRANT_API_KEY
GROQ_API_KEY
APP_ENV
```

### Modal (viora-modal)
- Auth via CLI token (not .env)
- `GROQ_API_KEY` stored in Modal secret `viora-secrets`

---

## 15. Infra Details

| Service | Detail |
|---------|--------|
| **Render** | Service URL: `viora-2.onrender.com` · Root dir: `viora-backend` · Start cmd: `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| **Modal** | Workspace: `gawadearyan2` · App: `viora-pipeline` · Auth: `~/.modal.toml` |
| **Supabase** | Project ID: `nqzsmvyzeclzbwfsoilw` · Storage bucket: `viora-videos` · RLS: OFF |
| **Qdrant** | Cloud free tier (1GB) · Connected via API key in Render env vars |
| **GitHub** | Repo: `Aryan1347/viora` (monorepo) |

---

## 16. Build Phases & Progress

| Phase | Scope | Status |
|-------|-------|--------|
| **Phase 1** | FastAPI + YouTube API + Modal pipeline (CLIP + Whisper + all signals) + Groq brief + Supabase storage + basic React UI | 🔧 In progress |
| **Phase 2** | Progressive channel memory + threshold unlock system + channel dashboard + Recharts charts + LangGraph agentic loop | ⏳ Not started |
| **Phase 3** | Landing page (Lovable/v0 + GSAP) + Framer Motion reveals + Qdrant similarity search + full polish | ⏳ Not started |

### Phase 1 — Step-by-step progress

| Step | Task | Status |
|------|------|--------|
| 1 | FastAPI skeleton · Supabase + Qdrant connected · `/health` live and returning ok | ✅ Done |
| 2 | YouTube Data API v3 integrated · `POST /analyze/youtube` returning metadata + comments (200 confirmed) | ✅ Done |
| 3a | Supabase Storage bucket `viora-videos` created | ✅ Done |
| 3b | `upload_video()` added to `supabase.py` using `get_supabase()` (not bare `supabase`) | ✅ Done |
| 3c | `POST /analyze/upload` route built — Form + UploadFile, error handling, `python-multipart` in requirements | ✅ Built — needs deploy |
| 3d | `trigger_pipeline` stub in `routes.py` (uuid stub — returns fake task_id for now) | ✅ Built — needs deploy |
| 4 | Modal `pipeline.py` full rewrite — all 8 steps written + orchestrator `run_pipeline` | ✅ Written — needs deploy + test |
| 5 | Deploy pipeline to Modal · test `extract_frames.remote()` with local mp4 first | ⏳ Next |
| 6 | Replace `trigger_pipeline` stub with real `run_pipeline.remote()` call from Render | ⏳ Next |
| 7 | Return structured audit JSON to caller | ⏳ Next |
| 8 | Basic React UI — URL input + file upload + report display | ⏳ Not started |

---

## 17. Known Issues / Gotchas

| Issue | Detail |
|-------|--------|
| `test-download` route | `GET /api/v1/test-download` still in `routes.py` — delete before next deploy |
| `supabase.py` bare call | Old version called `supabase.storage` directly without `get_supabase()` — fixed but confirm in repo |
| `metadata['video_id']` | `fetch_youtube_data` returns a Pydantic model, not a dict — use `metadata.video_id` not `metadata['video_id']` |
| `python-multipart` | Must be in `requirements.txt` for FastAPI `Form(...)` to work — confirm it's there |
| Modal cold start | First call after inactivity takes ~30–60s to spin up — acceptable for free tier |
| Frame paths in Modal | `extract_frames` writes to `/tmp/viora_frames/` — paths are local to the Modal container; subsequent functions in the same `run_pipeline` call share the same container so paths are valid |

---

## 18. Next Session — Exact Steps

1. Delete `GET /api/v1/test-download` from `routes.py`
2. Confirm `python-multipart` is in `viora-backend/requirements.txt`
3. Push to GitHub → Render auto-deploys
4. Test `POST /analyze/upload` via Postman — confirm file appears in Supabase Storage bucket `viora-videos`
5. Set Modal secret: `modal secret create viora-secrets GROQ_API_KEY=your_key_here`
6. Deploy Modal pipeline: `modal deploy viora-modal/pipeline.py`
7. Test `extract_frames.remote()` in isolation with a local mp4 — confirm frames return before running full pipeline
8. Replace `trigger_pipeline` stub in `routes.py` with real `run_pipeline.remote()` call
9. Test full end-to-end: paste URL + upload mp4 → get audit JSON back
10. Start basic React UI once backend is confirmed working end-to-end

---

*VIORA · Single Source of Truth · Built by Aryan Vithal Gawade · 2026*
