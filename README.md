# SpendSaathi

An auditable creator-sponsorship planning co-pilot for Indian tech YouTube campaigns. Turn a one- or two-sentence campaign goal and INR budget (for example, `₹10,00,000`) into a constrained creator allocation plan with **Low / Likely / High** view predictions, `"Why not this creator?"` counterfactuals, `"What Changed"` budget-cut diffs (`kept` / `reduced` / `dropped`), `"How We Know"` benchmark cards, per-creator `"What Could Prove Us Wrong"` checkpoints, **offline fallback**, and **ASCI advertising-disclosure** enforcement.

---

## Problem

Brands pay creators upfront before knowing whether sponsored content will work:
- **Follower counts mislead** — large legacy channels can mask cooling view trends and high sponsor fatigue.
- **Trends expire** — trailing averages react too slowly when momentum fades or topic fit shifts.
- **Numbers may be uneven** — occasional viral or giveaway view spikes often have shallow comment/like depth.
- **Rising creators are missed** — smaller Indian tech channels with fast-rising view trajectories deliver stronger cost-per-view (`CPV`) than bloated mega-channels.

---

## Core Guardrails

- **No LLM-invented numbers:** Any optional backend LLM (`LLM_API_KEY`) only interprets qualitative goal intent and formats wording. All view predictions, CPVs, fee allocations, diffs, and constraint checks come strictly from **SQLite**, **LightGBM**, and **PuLP**.
- **Keyless Demo Mode & Offline Fallback:** Works out-of-the-box without `LLM_API_KEY` or `YOUTUBE_API_KEY`. Even if the backend or internet goes offline, the frontend automatically switches to a deterministic client-side branch-and-bound fallback backed by a pre-exported real LightGBM snapshot ([offlineDemoSnapshot.json](frontend/src/data/offlineDemoSnapshot.json)) and template explanations.
- **Explicit labels & claims boundary:** All synthetic records are labeled **`Demo data`**, all creator fees are labeled **`estimate`**s, and SpendSaathi **never claims** sales, conversions, ROI, or certain fraud detection.
- **YouTube API Terms Compliance Gate:** Live YouTube Data API v3 persistence (>30 days), derived-metric storage, and ML training (`videoTrainability` default `None`) are blocked until policy conflicts are resolved ([docs/YOUTUBE_API_TERMS.md](docs/YOUTUBE_API_TERMS.md)).
- **ASCI Advertising-Disclosure Reminder:** Final approval requires acknowledging the Advertising Standards Council of India (ASCI) YouTube sponsorship checklist (`#Ad` / `#Sponsored`, 10-second verbal mention, on-screen overlay, first 2 lines of description).

---

## Screenshots

### Home & One-Click `"Load example campaign"`
![SpendSaathi Home Screen](docs/screenshots/home.png)

### Plan Workspace: `"What Changed"` (`₹10,00,000 → ₹6,00,000`), Chat Q&A, and ASCI Approval
![SpendSaathi Plan Workspace](docs/screenshots/plan-workspace.png)

### `"How We Know"` & `"What Could Prove Us Wrong"` Per-Creator Checkpoints
![SpendSaathi Evidence and Checkpoints](docs/screenshots/plan-evidence.png)

### Creator Detail (Trajectory & Caution Notes)
![SpendSaathi Creator Detail](docs/screenshots/creator-detail.png)

### Compare Indian Tech YouTube Creators
![SpendSaathi Compare Creators](docs/screenshots/compare.png)

### Model Accuracy vs. 10-Video Median & YouTube API Terms Gate
![SpendSaathi Model Accuracy and Terms](docs/screenshots/accuracy.png)

---

## Architecture

```mermaid
flowchart TD
    User["Campaign Manager (Browser)"] -->|"1-2 sentence goal / Load example / Chat / Cut budget"| NextUI["Next.js 15 + TypeScript + Tailwind UI"]

    NextUI -->|"REST JSON + CSV (online)"| FastAPI["FastAPI Backend (backend/app/api)"]
    NextUI -->|"Automatic fallback (offline / no backend)"| OfflineEngine["Client Offline Fallback (offlineFallback.ts + offlineDemoSnapshot.json)"]

    FastAPI --> GoalLLM["Goal & Chat Interpreter (backend-only optional LLM + deterministic fallback)"]
    FastAPI --> DB["SQLite (creators, videos, model_runs, plans, revisions, messages)"]
    FastAPI --> LGBM["LightGBM Quantile Models (P10 Low / P50 Likely / P90 High, past-only features)"]
    FastAPI --> PuLP["PuLP MILP Optimiser (CBC solver: Dedicated vs Reduced 60s Integration, caps, reserve, rising share)"]

    LGBM -->|"Trained on chronological split"| DB
    PuLP -->|"Reads creator forecasts & fees"| DB
    YT["Terms-Gated YouTube Data API v3 Collector"] -.->|"Blocked by default until 3 terms conflicts resolved"| DB
```

---

## What We Built vs. Which Libraries & APIs We Used

| Area | What We Built in SpendSaathi | Libraries & External APIs Used |
| --- | --- | --- |
| **Data & Compliance Gate** | Relational SQLite schema (`creators`, `videos`, `model_runs`, `creator_predictions`, `plans`, `plan_revisions`, `plan_messages`), deterministic 18-creator / 592-video Indian tech YouTube demo seed (`Demo data`, `estimate` fees), and terms-conflict blocker | Python `sqlite3`, `numpy`, `httpx`; **YouTube Data API v3** (`channels`, `playlistItems`, `videos`) & **YouTube Video Third-Party Trainability API** (`videoTrainability.get`) *(terms-gated)* |
| **ML Forecasting** | Strictly past-only temporal feature pipeline (`trend_ratio_3_over_10`, `trend_slope_last_10`, `past_sponsored_effect`, engagement lags), chronological split evaluator, `median_last_10_videos` benchmark, cautious anomaly signals, and persisted `model_metrics.json` | `lightgbm` (`LGBMRegressor` quantile `0.10`/`0.50`/`0.90`), `scikit-learn` (MAE/RMSE/MAPE), `pandas`, `numpy` |
| **Budget Optimiser** | Two-tier MILP formulation (`Dedicated 100%` vs `Reduced 60s Integration 60%`), hard `spend + reserve <= budget` enforcement, single-creator cap, rising-creator minimum spend share, lock/remove constraints, `"Why not this creator?"` counterfactuals, and per-creator checkpoints | `pulp` (`PULP_CBC_CMD` MILP solver) |
| **Backend API & Conversational Engine** | FastAPI routes (`/api/plans`, `/chat`, `/approve`, `/export.csv`, `/api/demo/reset`, `/api/creators`, `/api/accuracy`), Indian Rupee parser (`₹10,00,000`, `6 lakh`, `1.2 cr`), `kept` / `reduced` / `dropped` / `added` diff tracker, and ASCI disclosure checklist | `fastapi`, `uvicorn`, `pydantic`, `python-dotenv`, `httpx` (optional backend-only OpenAI-compatible chat completions endpoint when `LLM_API_KEY` is set) |
| **Web Frontend & Offline Fallback** | 5 responsive App Router screens with custom SVG Rupee-signal logo & favicon, light/dark theme, Indian `en-IN` formatting, `Load example campaign`, `What Changed`, `How We Know`, interactive per-creator checkpoints, `Reset Demo`, and client-side exact branch-and-bound offline fallback | `next` (App Router), `react`, `typescript`, `tailwindcss`, `lucide-react` |
| **Verification & Security** | Staged-file secret scanner (`check_secrets.py`), 21 pytest unit/integration tests, 3 frontend Node tests, and dual-server keyless smoke check (`smoke_live_demo.py`) | `pytest`, `ruff`, `eslint`, Node built-in test runner (`node --test`) |

---

## Setup Guide (Keyless Demo Mode)

### Prerequisites
- Python **3.12+**
- Node.js **22+** (or 20+ with npm)

### 1. Clone & Optional Environment File
```powershell
git clone https://github.com/Sejalsoni30/SpendSaathi.git
cd SpendSaathi
# Optional: copy .env.example to .env (defaults work out-of-the-box with zero API keys)
Copy-Item .env.example .env
```

### 2. Start Backend (FastAPI on `http://localhost:8000`)
```powershell
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

$env:PYTHONPATH = "backend"
$env:SPENDSAATHI_DEMO_MODE = "true"
backend\.venv\Scripts\uvicorn.exe app.api.main:app --reload --port 8000
```
*(macOS/Linux: `source backend/.venv/bin/activate && PYTHONPATH=backend SPENDSAATHI_DEMO_MODE=true uvicorn app.api.main:app --reload --port 8000`)*

### 3. Start Frontend (Next.js on `http://localhost:3000`)
```powershell
cd frontend
npm install
npm run dev
```
Open **`http://localhost:3000`**, click **`Load example campaign`**, test **`Why not Aarav Gadgets Hindi?`**, click **`Cut budget to ₹6,00,000`** to inspect **`What Changed`**, and review **`How We Know`** and **`What Could Prove Us Wrong`**.

### 4. Run All Verification Suites
```powershell
# Backend lint + tests (21 tests)
backend\.venv\Scripts\ruff.exe check backend scripts
backend\.venv\Scripts\pytest.exe backend\tests -v

# Frontend unit tests, typecheck, ESLint, production build
cd frontend
npm run test
npm run typecheck
npm run lint
npm run build
```

---

## Model Benchmark Summary (Real Saved Metrics)

Evaluated chronologically on synthetic Indian tech YouTube timelines ([model_metrics.json](backend/artifacts/model_metrics.json), cutoff `2026-10-12T12:00:00Z`, `308` train rows, `105` test rows, strictly past-only features):

| Metric | LightGBM (`P50` Likely) | Baseline (`Median Last 10 Videos`) |
| --- | ---: | ---: |
| **MAE (views)** | **53,251.07** (`+4.65%` better) | 55,847.54 |
| **MAPE** | **26.31%** | 29.80% |
| **RMSE (views)** | 96,848.43 | 95,092.15 |
| **Empirical P10–P90 Coverage** | **62.86%** | — |

---

## Limitations

1. **Synthetic Demo Data & Fee Estimates:** The 18 channels and 592 video uploads are synthetic `Demo data`; creator pricing reflects planning `estimate`s rather than binding rate cards.
2. **Policy-Gated Real YouTube Ingestion:** Live storage (>30 days), derived-metric persistence, and ML training on non-opted-in creator videos conflict with YouTube API Services policies ([docs/YOUTUBE_API_TERMS.md](docs/YOUTUBE_API_TERMS.md)) and remain gated off by default.
3. **Interval Calibration & Spike Variance:** On ~30–35 uploads per channel, empirical P10–P90 coverage is `62.86%` (narrower than a nominal 80% interval), and viral outlier spikes raise RMSE (`96.8K` vs `95.1K`).
4. **No Sales, ROI, or Fraud Certainty Claims:** Forecasts estimate views and engagement only. Anomaly flags highlight engagement-to-view mismatches for manual inspection, never certain fraud proof.
5. **Two-Format Granularity:** Each creator is modeled as either a `Dedicated video (100%)` or a `60s Integration (60%)` rather than multi-month retainer bundles.

---

## Demo Walkthrough

See [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) for the **3-minute timed demo script**.
