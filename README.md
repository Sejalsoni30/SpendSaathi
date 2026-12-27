# SpendSaathi

> **SpendSaathi** — An AI-native co-pilot that turns a plain-language campaign goal and budget (e.g., `₹10,00,000`) into an actionable creator spending plan.

[![EnCode 2027 x Live2.ai](https://img.shields.io/badge/Hackathon-EnCode%202027%20%C3%97%20Live2.ai%20(%22Spend%20It%20Right%22)-6366f1)](https://github.com/Sejalsoni30/SpendSaathi)
[![Live Prototype](https://img.shields.io/badge/Live%20Prototype-spend--saathi.vercel.app-10b981)](https://spend-saathi.vercel.app/)
[![5-Page PDF Report](https://img.shields.io/badge/5--Page%20PDF%20Report-Read%20on%20Google%20Drive-f59e0b)](https://drive.google.com/file/d/13lMnx7yU2swJqqjLl4sOFfd0fIOuriKn/view?usp=sharing)
[![2-Min Demo Video](https://img.shields.io/badge/2--Min%20Demo%20Video-Watch%20on%20Google%20Drive-ef4444)](https://drive.google.com/file/d/1U-pmMo57i05V500yMG5jDprRvxYxVuYs/view?usp=drive_link)

### Submission Links

| Deliverable | Link / Placeholder |
| --- | --- |
| **Live Prototype URL** | **[https://spend-saathi.vercel.app/](https://spend-saathi.vercel.app/)** |
| **5-Page PDF Report** | **[Read 5-Page PDF Report (Google Drive)](https://drive.google.com/file/d/13lMnx7yU2swJqqjLl4sOFfd0fIOuriKn/view?usp=sharing)** |
| **2-Minute Demo Video URL** | **[Watch Demo Video (Google Drive)](https://drive.google.com/file/d/1U-pmMo57i05V500yMG5jDprRvxYxVuYs/view?usp=drive_link)** |
| **3-Minute Demo Script** | [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) |
| **YouTube API Policy Audit** | [docs/YOUTUBE_API_TERMS.md](docs/YOUTUBE_API_TERMS.md) |

---

## What Makes It AI-Native

Brands pay creators before knowing whether sponsored content will work. Mega-subscriber counts hide cooling view trajectories and sponsor fatigue, sudden spikes mask shallow engagement depth, and high-efficiency rising creators are overlooked behind rigid spreadsheet filters.

**SpendSaathi turns planning into a verifiable conversation:**

- **Plain-language campaign entry (no search forms or filters):** Starts from a manager's goal written in 1–2 sentences (e.g., *"Launch our new flagship 5G smartphone camera across Indian tech YouTube creators in Hindi and Hinglish with a ₹10,00,000 budget, keeping steady reach and backing rising creators."*).
- **Decision-grade plan with Low-to-High confidence ranges:** Recommends **whom to back**, **format & budget share** (`Dedicated 100%` vs. `60s Integration 60%`), **expected outcomes as P10 Low / P50 Likely / P90 High ranges**, **what was given up** (opportunity costs), and **what could prove the plan wrong** (per-creator pre-booking checkpoints).
- **Adapts dynamically to pushback:** Managers challenge decisions directly in chat — e.g., *"Why not Aarav Gadgets Hindi?"* (returns fee cap, trend, CPV, and displacement trade-offs) or *"Cut the budget to ₹6,00,000"* (re-solves via PuLP MILP under strict reserve/cap/rising-share constraints and renders a `kept` / `reduced` / `dropped` / `added` before/after diff).
- **Keyless demo & offline resilience:** Runs out-of-the-box without external API keys (`SPENDSAATHI_DEMO_MODE=true`), switches automatically to an in-browser deterministic branch-and-bound solver ([offlineFallback.ts](frontend/src/lib/offlineFallback.ts)) over a real ML snapshot ([offlineDemoSnapshot.json](frontend/src/data/offlineDemoSnapshot.json)) if offline, and enforces the **ASCI advertising-disclosure checklist** before final plan approval.

<details>
<summary>Visual Preview — UI Screenshots Across All 5 Screens</summary>

- **Home & One-Click `"Load example campaign"`:** ![SpendSaathi Home](docs/screenshots/home.png)
- **Plan Workspace (`₹10,00,000 → ₹6,00,000` Diff & Chat):** ![SpendSaathi Plan Workspace](docs/screenshots/plan-workspace.png)
- **How We Know & Per-Creator Checkpoints:** ![SpendSaathi Evidence](docs/screenshots/plan-evidence.png)
- **Creator Detail Trajectory & Cautious Notes:** ![SpendSaathi Creator Detail](docs/screenshots/creator-detail.png)
- **Compare Creators:** ![SpendSaathi Compare](docs/screenshots/compare.png)
- **Model Accuracy & YouTube Terms Gate:** ![SpendSaathi Accuracy](docs/screenshots/accuracy.png)

</details>

---

## System Design (Three Agents Behind One Experience)

SpendSaathi orchestrates three focused analytical modules (**Trend Scout**, **Influencer Intel**, and **Campaign Auditor**) behind a single conversational workspace, reconciled mathematically by the **PuLP MILP Budget Optimiser**:

```mermaid
flowchart TD
    Manager["Campaign Manager\n(Plain-Language Goal, Chat & Pushback)"]
    CoPilot["Conversational Co-Pilot\n(interpreter.py & chat.py — backend-only optional LLM + deterministic parser)"]

    Manager -->|"1-2 sentence goal / 'Cut the budget to ₹6,00,000' / 'Why not this creator?'"| CoPilot

    subgraph ThreeAgents["Three Agents Behind One Experience"]
        TS["1. Trend Scout\n(features.py)\nForecasts rising topics, seasonality,\n3v10 momentum ratio & upload slope"]
        II["2. Influencer Intel\n(predictor.py — LightGBM Quantiles)\nTrained P10 / P50 / P90 view models\nfrom strictly past-only upload history"]
        CA["3. Campaign Auditor\n(predictor.py & allocator.py)\nSpots view-spike vs. engagement mismatches,\nsponsor saturation, brand fit & ASCI rules"]
    end

    CoPilot -->|"Niches, languages, INR budget & risk posture"| TS
    CoPilot -->|"Past-only upload frame & topic target"| II
    CoPilot -->|"Audience tags & lock/remove constraints"| CA

    TS -->|"Trend velocity, topic code & rising flag"| Reconcile["Agent Reconciliation & PuLP MILP Optimiser\n(allocator.py)\nRisk-adjusted utility, 10% reserve, 35% cap,\n>=25% rising share, Dedicated vs. 60s Integration"]
    II -->|"Low / Likely / High view bands & CPV"| Reconcile
    CA -->|"Goal-fit multiplier & risk_discount"| Reconcile

    Reconcile -->|"Plan, What Changed diff, Why Not & Checkpoints"| Workspace["Next.js Plan Workspace\n(online FastAPI or offlineFallback.ts)"]
    Workspace --> Manager
```

### How Each Agent Works

1. **Trend Scout** ([backend/app/ml/features.py](backend/app/ml/features.py)) tracks channel upload momentum (`trend_ratio_3_over_10`, `trend_slope_last_10`), seasonal cycles (`month_sin`, `month_cos`), content categories (`topic_code`), and emerging channels (`is_rising_flag`) so rising talent surfaces before lagging subscriber counts catch up.
2. **Influencer Intel** ([backend/app/ml/predictor.py](backend/app/ml/predictor.py)) executes three trained **LightGBM quantile models** (`alpha = 0.10`, `0.50`, `0.90` on `log1p(views)`) — **not prompting alone** — forecasting post-level Low / Likely / High views strictly from chronological prior uploads (`published_at < target_published_at`), compared against the channel's trailing 10-video median.
3. **Campaign Auditor** ([backend/app/ml/predictor.py](backend/app/ml/predictor.py), [backend/app/optimiser/allocator.py](backend/app/optimiser/allocator.py), [backend/app/llm/chat.py](backend/app/llm/chat.py)) computes neutral risk indicators (irregular view spikes with lower engagement depth, 30%+ recent sponsor density), evaluates brand fit (`niche`, `language`, `audience_fit_tags`), enforces hard financial constraints (`spend + reserve <= budget`, 35% single-creator cap, 25% minimum rising-creator share), and requires ASCI disclosure confirmation before plan approval.

### How Agent Disagreements Are Resolved & Communicated

When agents disagree — for example, **Trend Scout** detects strong momentum or high P90 reach upside while **Campaign Auditor** flags irregular engagement-to-view spikes or high sponsorship frequency — SpendSaathi avoids silent black-box scoring:

1. **Risk-adjusted utility balancing (`_creator_utility` in `allocator.py`):** Downside-weighted expected outcomes (`0.72 * likely + 0.28 * low + 5.0 * expected_engagements`) are scaled by brand fit (`fit_mult`) and penalized by `risk_discount = max(0.35, 1.0 - risk_aversion * risk_score)`. Manager intent governs trade-off weight: a *"steady / conservative"* goal sets `risk_aversion = 0.65` (favoring Campaign Auditor), while *"aggressive / max reach"* sets `0.25` (favoring Trend Scout).
2. **Constrained MILP allocation & format downgrades:** PuLP solves globally across `Dedicated video (100% fee)` and `60s Integration (60% fee)` options so rising or flagged slots can be scaled safely or replaced inside `spend + reserve <= budget`.
3. **Explicit surface to the manager:** Every conflict becomes readable evidence:
   - Unselected channels appear in **`"Why Not This Creator?"`** with exact cap/CPV/risk reasons and displaced-spend trade-offs.
   - Selected channels carrying warning flags display an **`elevated` `"What Could Prove Us Wrong"` checkpoint** urging manual comment/retention checks before booking — framed neutrally as human verification, never an accusation of fraud.

---

## Data Sources, Privacy & Labeling

### Public Data Sources, Date Range & Post Count

| Source / Mode | Scope & Status | Verified Count & Date Range |
| --- | --- | --- |
| **Active Keyless Benchmark (`SPENDSAATHI_DEMO_MODE=true`)** | Curated synthetic Indian tech YouTube benchmark covering `6` niches (`smartphones`, `laptops_pc`, `ai_coding`, `budget_gadgets`, `audio_wearables`, `tech_explainers`) and `5` languages (`Hindi`, `Hinglish`, `English`, `Tamil`, `Telugu`) | **`18` creators**, **`593` posts (`videos`)** spanning **`2025-09-11` to `2026-12-19`** (snapshot reference timestamp: `2026-12-20T12:00:00Z`) |
| **Live Public YouTube Collector ([youtube_collector.py](backend/app/data/youtube_collector.py))** | Uses YouTube Data API v3 (`channels`, `playlistItems`, `videos`) & `videoTrainability.get` on public channels | **Gated off by default** after identifying 3 YouTube Developer Policy conflicts ([docs/YOUTUBE_API_TERMS.md](docs/YOUTUBE_API_TERMS.md)): >30-day storage rule (Section III.E.4), derived-metric storage limits, and `videoTrainability` default `permitted: ["None"]` |

### Real vs. Simulated Fields

| Field / Artifact | Real vs. Simulated | Labeling in Code & UI |
| --- | --- | --- |
| Creator profiles, handles, subscriber counts, historical post views/likes/comments, sponsor tags | **Simulated** synthetic dataset | Explicitly labeled **`Demo data`** in SQLite & UI |
| Creator sponsorship fees (`₹48,000`–`₹4,20,000`) | **Simulated** planning assumptions | Explicitly labeled **`estimate`** (`fee_label = "estimate"`) |
| Brand names, campaign goals & budget prompts | **Simulated** demo scenarios | Presented as example / template briefs |
| LightGBM quantile predictions, baseline medians, PuLP allocations, diffs & held-out metrics | **Real computed outputs** over the dataset | Saved in `model_metrics.json` & SQLite |
| YouTube Data API v3 compliance gate & optional Firestore REST sync | **Real platform code** | Live YT ML training & persistence blocked by default |

### Privacy, Ethics & Strict LLM Guardrail

- **Public accounts only & creator identity masking:** Collector architecture targets only public channel/video endpoints (no private analytics scraping). All default demo workspaces use synthetic personas (`Demo data`), and real creator names/channel IDs are masked/hidden across public hackathon submissions (`creator_id` / anonymized handles).
- **No direct creator contact:** Zero collection of creator emails/phone numbers and zero automated outreach.
- **Suspicious metrics framed as checks, never accusations:** Irregular spikes or low engagement depth are presented solely as cautious pre-booking review prompts (*"indicator only, not proof of fraud"*). SpendSaathi makes **no claims of sales conversions, financial ROI, or certain fraud detection**.
- **LLM boundary (`LLM_API_KEY`, backend-only & optional):** Used **only** for qualitative goal understanding, intent normalization, and conversational phrasing ([interpreter.py](backend/app/llm/interpreter.py), [chat.py](backend/app/llm/chat.py)). **All numbers** (predicted views, CPVs, fees, constraints, diffs, evaluation scores) originate deterministically from **SQLite**, **LightGBM**, and **PuLP** — never invented by an LLM.

---

## Model & 4 Honest Evaluation Checks

**Influencer Intel Model & Code Location:** Three quantile **LightGBM** regressors (`LGBMRegressor(objective="quantile")` for `alpha = 0.10` Low, `0.50` Likely, `0.90` High) trained on `log1p(views)` across `24` features ([backend/app/ml/features.py](backend/app/ml/features.py), [backend/app/ml/predictor.py](backend/app/ml/predictor.py)). Requiring at least `10` prior uploads per creator (`min_prior_videos=10`) produces `413` supervised rows across `18` creators (`593 - 18×10`), evaluated chronologically and saved to [backend/artifacts/model_metrics.json](backend/artifacts/model_metrics.json).

> **Note:** Verified metrics below (`run_20261227T103658Z_807aa9`) were measured on the `593`-post synthetic `Demo data` benchmark. Unexecuted benchmark checks remain explicitly marked as `[Pending]` placeholders — no fake numbers are invented.

| Check | Evaluation Criterion | Exact Protocol in SpendSaathi | Saved Result (`Demo data`, `run_20261227T103658Z_807aa9`) / Placeholder | Honest Notes & Disclosures |
| --- | --- | --- | --- | --- |
| **1** | **Temporal Split** | Chronological cutoff at **`2026-10-12T12:00:00Z`**: train strictly on **`308` older posts** (`< cutoff`), evaluate on **`105` newer posts** (`>= cutoff`). All rolling view, trend, engagement & sponsor features obey `published_at < target_published_at`. | • Train / Test rows: **`308` / `105`**<br>• LightGBM MAE: **`53,251.07` views**<br>• LightGBM MAPE: **`26.31%`**<br>• LightGBM RMSE: **`96,848.43` views** | **Disclosed later-recorded fields:** Channel profile fields (`log_subscribers`, `is_rising_flag`, `niche_code`, `language_code`) are snapshot-time values (`2026-12-20`), not historical per-upload follower snapshots. |
| **2** | **Two-Baseline Comparison** | Compare trained LightGBM (`P50`) against:<br>1. **Baseline 1:** Creator's trailing 10-video median (`median_last_10_videos`)<br>2. **Baseline 2:** Prompted **LLM Guess** baseline (no trained tree model) | **Baseline 1 (`median_last_10_videos`):**<br>• MAE: **`55,847.54` views** (LightGBM **`+4.65%` better**)<br>• MAPE: **`29.80%`** vs. LightGBM **`26.31%`**<br>• RMSE: **`95,092.15`** vs. LightGBM `96,848.43`<br><br>**Baseline 2 (LLM Guess):**<br>• MAE: `[Pending — fill exact metric]`<br>• MAPE: `[Pending — fill exact metric]` | Baseline 1 is live in `model_metrics.json` & `/accuracy`. LightGBM beats Baseline 1 on MAE and MAPE; heavy viral spikes push LightGBM RMSE slightly above Baseline 1. Baseline 2 evaluation script pending. |
| **3** | **Confidence Calibration** | Share of held-out actual video outcomes falling within predicted `[P10 Low, P90 High]` bounds (nominal `80%` target band). | • Empirical P10–P90 coverage: **`62.86%`** (`105` held-out posts)<br>• `log1p` pinball losses: Low **`0.0575`**, Likely **`0.1536`**, High **`0.1070`** | Interval is ~17 percentage points narrower than nominal `80%` on `~30–35` uploads per channel; needs conformal calibration or deeper upload history for calibrated 80% bounds. |
| **4** | **Budget / Plan Backtest** | Evaluate **SpendSaathi picks vs. Most-Followed Creators** on realized held-out later posts using the same budget (`₹10,00,000`), caps, reserve, and assumed `estimate` fees. | • **SpendSaathi Picks (Realized Test Views / CPV):** `[Pending — fill exact metric]`<br>• **Most-Followed Picks (Realized Test Views / CPV):** `[Pending — fill exact metric]`<br>• **Spend Efficiency Lift (%):** `[Pending — fill exact metric]` | Plan-time CPV trade-offs (e.g., backed vs. skipped high-sub creator CPVs) are shown in `"Why Not This Creator?"`, while multi-post realized held-out portfolio backtest metrics remain pending. |

---

## Repository Structure

```text
SpendSaathi/
├── .env.example                           # Environment template (never commit .env or real keys)
├── .gitignore                             # Ignores .env*, SQLite DBs, .venv, node_modules, model bundle
├── SPEC.md                                # Project specification & milestone checklist
├── README.md                              # Repository documentation & reproduction guide
├── firebase.json                          # Optional Firebase / Firestore config
├── firestore.rules
├── firestore.indexes.json
├── backend/
│   ├── pyproject.toml                     # Pytest + Ruff config (Python 3.12)
│   ├── requirements.txt                   # FastAPI, LightGBM, PuLP, scikit-learn, pandas, pytest, ruff
│   ├── artifacts/
│   │   └── model_metrics.json             # Saved chronological split evaluation metrics & importances
│   ├── app/
│   │   ├── config.py                      # Backend settings dataclass (reads .env, demo mode defaults)
│   │   ├── api/
│   │   │   ├── main.py                    # FastAPI routes (/health, plans, chat, approve, CSV, demo reset)
│   │   │   ├── schemas.py                 # Pydantic request/response schemas
│   │   │   └── service.py                 # Orchestration, plan revisions & kept/reduced/dropped diffs
│   │   ├── data/
│   │   │   ├── database.py                # SQLite schema & session manager
│   │   │   ├── demo_seed.py               # 18-creator / 593-video synthetic benchmark seeder
│   │   │   ├── firebase_db.py             # Optional Cloud Firestore REST sync client
│   │   │   └── youtube_collector.py       # Terms-gated YouTube Data API v3 & videoTrainability client
│   │   ├── llm/
│   │   │   ├── interpreter.py             # INR parser, deterministic/LLM goal interpreter & narratives
│   │   │   └── chat.py                    # Conversational Q&A, pushback router & ASCI disclosure rules
│   │   ├── ml/
│   │   │   ├── features.py                # 24 strictly past-only + snapshot features
│   │   │   └── predictor.py               # Time-split LightGBM P10/P50/P90 trainer & risk flagger
│   │   └── optimiser/
│   │       └── allocator.py               # PuLP CBC MILP solver (Dedicated vs. 60s Integration, caps, checkpoints)
│   └── tests/                             # test_setup, test_data_layer, test_model, test_optimiser, test_api, test_chat_approval, test_firebase, test_end_to_end_demo
├── frontend/
│   ├── package.json                       # Next.js 15, React 19, TypeScript, Tailwind CSS, Firebase SDK
│   ├── next.config.ts
│   ├── tailwind.config.ts
│   ├── tsconfig.json
│   ├── eslint.config.mjs
│   ├── src/
│   │   ├── app/                           # App Router pages: /, /plans/[id], /creators/[id], /compare, /accuracy
│   │   ├── components/                    # Navbar, BrandLogo, CreatorTrendChart, WhatChangedPanel, HowWeKnowPanel, ProveWrongCard, PlanChatPanel
│   │   ├── data/offlineDemoSnapshot.json  # Exported LightGBM + SQLite snapshot for client fallback
│   │   └── lib/                           # api.ts, format.ts (en-IN ₹), offlineFallback.ts, firebase.ts
│   └── tests/                             # format.test.mts, offlineFallback.test.mts
├── docs/
│   ├── DEMO_SCRIPT.md                     # Timed 3-minute live demo walkthrough
│   ├── YOUTUBE_API_TERMS.md               # Policy conflict report (30-day cache, derived data, ML opt-in)
│   └── screenshots/                       # Captured screenshots across all screens
└── scripts/
    ├── check_secrets.py                   # Scans staged git files for API keys & forbidden .env files
    ├── export_offline_snapshot.py         # Regenerates frontend/src/data/offlineDemoSnapshot.json
    └── smoke_live_demo.py                 # Dual-server keyless E2E smoke test (FastAPI + Next.js)
```

---

## Exact Steps to Reproduce (Setup & Run)

### Prerequisites

- **Python `3.12+`** (verified on Python `3.12.10`)
- **Node.js `22+`** & **npm `10+`** (verified on Node `24.14.1` and npm `11.11.0`; `.mts` unit tests use `--experimental-strip-types`)
- **Git**

### Step 1: Clone the Repository

```bash
git clone https://github.com/Sejalsoni30/SpendSaathi.git
cd SpendSaathi
```

### Step 2: Set Up `.env` from `.env.example` (Never Expose Keys)

By default, `SPENDSAATHI_DEMO_MODE=true` runs the entire pipeline **without any API keys**. Never commit `.env` or `frontend/.env.local`.

**macOS / Linux (Bash):**
```bash
cp .env.example .env
```

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

Check staged files for accidental keys before any commit:
```bash
python scripts/check_secrets.py
```

### Step 3: Prepare Data, Train & Evaluate the Influencer Intel Model

Create the Python virtual environment, install dependencies, seed the `18`-creator / `593`-video dataset into SQLite, train the chronological LightGBM quantile models (`P10` / `P50` / `P90`), save evaluation metrics to `backend/artifacts/model_metrics.json`, and run backend lint & tests:

**macOS / Linux (Bash):**
```bash
python3 -m venv backend/.venv
source backend/.venv/bin/activate
pip install -r backend/requirements.txt

PYTHONPATH=backend SPENDSAATHI_DEMO_MODE=true python -c "
import json
from pathlib import Path
from app.ml.predictor import train_and_evaluate
m = train_and_evaluate(Path('backend/data/spendsaathi.db'))
print(json.dumps({
    'run_id': m['run_id'],
    'cutoff_date': m['cutoff_date'],
    'train_rows': m['train_rows'],
    'test_rows': m['test_rows'],
    'lightgbm': m['lightgbm'],
    'baseline_median_10': m['baseline_median_10'],
    'interval_coverage': m['interval_coverage'],
}, indent=2))
"

ruff check backend scripts
pytest backend/tests -v
```

**Windows (PowerShell):**
```powershell
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

$env:PYTHONPATH = "backend"
$env:SPENDSAATHI_DEMO_MODE = "true"
backend\.venv\Scripts\python.exe -c "import json; from pathlib import Path; from app.ml.predictor import train_and_evaluate; m = train_and_evaluate(Path('backend/data/spendsaathi.db')); print(json.dumps({'run_id': m['run_id'], 'cutoff_date': m['cutoff_date'], 'train_rows': m['train_rows'], 'test_rows': m['test_rows'], 'lightgbm': m['lightgbm'], 'baseline_median_10': m['baseline_median_10'], 'interval_coverage': m['interval_coverage']}, indent=2))"

backend\.venv\Scripts\ruff.exe check backend scripts
backend\.venv\Scripts\pytest.exe backend\tests -v
```

*(Optional: refresh the client offline snapshot after retraining with `python scripts/export_offline_snapshot.py`.)*

### Step 4: Run Backend & Frontend Locally

**Terminal 1 — FastAPI Backend (`http://localhost:8000`):**
```bash
# macOS / Linux
PYTHONPATH=backend SPENDSAATHI_DEMO_MODE=true uvicorn app.api.main:app --reload --port 8000
```
```powershell
# Windows (PowerShell)
$env:PYTHONPATH = "backend"
$env:SPENDSAATHI_DEMO_MODE = "true"
backend\.venv\Scripts\uvicorn.exe app.api.main:app --reload --port 8000
```

**Terminal 2 — Next.js Frontend (`http://localhost:3000`):**
```bash
cd frontend
npm install
npm run dev
```

Run all frontend checks (`test`, `typecheck`, `lint`, `build`) from `frontend/`:
```bash
npm run test
npm run typecheck
npm run lint
npm run build
```

Open **`http://localhost:3000`** (or the live app at **`https://spend-saathi.vercel.app/`**), click **`Load example campaign`**, test **`Why not Aarav Gadgets Hindi?`**, click **`Cut budget to ₹6,00,000`** to inspect **`What Changed`**, check **`How We Know`** and **`What Could Prove Us Wrong`**, and review the **ASCI advertising-disclosure checklist**.

---

## Limitations & Team Info

### Current Limitations & Assumptions

1. **Synthetic Demo Dataset & Estimated Fees:** By default, metrics and recommendations come from `18` synthetic Indian tech YouTube channels (`593` posts, `Demo data`) and simulated `estimate` creator fees rather than verified rate cards.
2. **YouTube API Compliance Gate:** Live YouTube data retention (>30 days), derived-metric storage, and ML training on creators whose `videoTrainability` is `None` remain blocked by default ([docs/YOUTUBE_API_TERMS.md](docs/YOUTUBE_API_TERMS.md)).
3. **Static Snapshot Attributes:** `log_subscribers`, `is_rising_flag`, `niche_code`, and `language_code` reflect snapshot-date channel state (`2026-12-20`) rather than historical per-video follower trajectories.
4. **Calibration & Pending Evaluation Checks:** Held-out P10–P90 empirical coverage is `62.86%` (narrower than a nominal `80%` band), and two comparative baselines (**LLM Guess Baseline** MAE/MAPE in Check 2 and **Held-Out Budget Portfolio Test vs. Most-Followed Creators** in Check 4) are not yet executed.
5. **Format & Scope Boundaries:** Models `Dedicated video (100%)` vs. `60s Integration (60%)` rather than multi-post retainers, and forecasts views and engagement only (never sales, conversions, ROI, or certain fraud detection).

### Team / Author

- **Sejal Soni** — [GitHub (`@Sejalsoni30`)](https://github.com/Sejalsoni30)
- Built for the **EnCode 2027 x Live2.ai ("Spend It Right")** Hackathon
