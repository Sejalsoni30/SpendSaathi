# SpendSaathi

An auditable creator-sponsorship planning co-pilot for Indian tech YouTube campaigns. Turn a one- or two-sentence campaign goal and INR budget (e.g. `₹10,00,000`) into a constrained creator mix with Low / Likely / High view forecasts, opportunity-cost trade-offs, conversational editing with before/after diffs, ASCI advertising-disclosure reminders, and CSV export.

---

## Core Guardrails & Product Principles

- **No LLM-invented numbers:** Any optional backend LLM (`LLM_API_KEY`) only assists with qualitative intent interpretation and narrative wording. Every view forecast, CPV, fee, constraint check, and before/after diff comes strictly from **SQLite data**, the **LightGBM quantile model**, or the **PuLP MILP optimiser**.
- **Keyless Demo Mode by default:** Works out-of-the-box without `LLM_API_KEY` or `YOUTUBE_API_KEY` using deterministic synthetic Indian tech YouTube creators (`Demo data`) and planning fee `estimate`s.
- **Strict claims boundary:** SpendSaathi forecasts views and engagement ranges only. It **does not claim** product sales, conversions, ROI, or certain fraud detection (engagement mismatches are flagged strictly as signals for manual review).
- **YouTube API Terms compliance gate:** Before storing or training on real YouTube API data, [docs/YOUTUBE_API_TERMS.md](docs/YOUTUBE_API_TERMS.md) and `YouTubeCollector` inspect and report three policy conflicts (30-day metadata storage cap under Developer Policies III.E.4, derived-metric restrictions, and `videoTrainability` default `None`).
- **ASCI disclosure enforcement:** Plan approval requires acknowledging the Advertising Standards Council of India (ASCI) YouTube sponsorship checklist (`#Ad` / `#Sponsored`, 10-second verbal mention, on-screen overlay, first two lines of description).

---

## Tech Stack

- **Frontend:** Next.js 15 (App Router), TypeScript, Tailwind CSS (responsive, light & dark modes, Indian Rupee `en-IN` formatting)
- **Backend:** FastAPI, Pydantic, SQLite (`sqlite3`)
- **ML Forecasting:** LightGBM quantile regressors (`P10` low, `P50` likely, `P90` high) using strictly past-only features on a chronological split
- **Optimiser:** PuLP MILP (`PULP_CBC_CMD`) enforcing creator caps, reserve buffer (`spend + reserve <= budget`), rising-creator minimum share, and creator lock/remove constraints

---

## Repository Layout

```text
SpendSaathi/
├── SPEC.md                     # Saved project brief & step-by-step specification
├── README.md                   # Setup guide, architecture, accuracy & limitations
├── .env.example                # Backend-only env template (no real keys)
├── .gitignore
├── docs/
│   ├── DEMO_SCRIPT.md          # 3-minute live walkthrough script
│   └── YOUTUBE_API_TERMS.md    # YouTube API Terms conflict review
├── scripts/
│   └── check_secrets.py        # Staged-file secret scanner
├── backend/
│   ├── requirements.txt
│   ├── pyproject.toml
│   ├── artifacts/
│   │   └── model_metrics.json  # Saved chronological time-split evaluation metrics
│   ├── app/
│   │   ├── config.py
│   │   ├── data/               # schema, deterministic demo dataset, YouTube collector
│   │   ├── ml/                 # past-only feature engineering & LightGBM predictor
│   │   ├── optimiser/          # PuLP MILP budget allocator
│   │   ├── llm/                # goal parser, narrative builder, conversational Q&A & ASCI
│   │   └── api/                # FastAPI endpoints & CSV export
│   └── tests/                  # Pytest unit & end-to-end integration tests
└── frontend/
    ├── package.json
    ├── src/app/                # Home (/), Plan Workspace (/plans/[id]), Creator Detail (/creators/[id]), Compare (/compare), Accuracy (/accuracy)
    ├── src/components/         # Navbar, Theme toggle, Chat & ASCI approval panel, SVG trend chart
    └── tests/                  # Frontend INR formatting tests
```

---

## Setup Guide (Keyless Demo Mode)

### Prerequisites
- Python **3.12+**
- Node.js **22+** (or 20+ with npm)

### 1. Clone and configure environment (optional)
```powershell
git clone https://github.com/Sejalsoni30/SpendSaathi.git
cd SpendSaathi
# Optional: copy .env.example to .env (defaults work out-of-the-box with zero keys)
Copy-Item .env.example .env
```

### 2. Backend setup & start (FastAPI on port `8000`)
```powershell
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# Run backend API (auto-seeds SQLite Demo data and trains LightGBM on first request)
$env:PYTHONPATH = "backend"
backend\.venv\Scripts\uvicorn.exe app.api.main:app --reload --port 8000
```
*(macOS/Linux: `source backend/.venv/bin/activate && PYTHONPATH=backend uvicorn app.api.main:app --reload --port 8000`)*

### 3. Frontend setup & start (Next.js on port `3000`)
```powershell
cd frontend
npm install
npm run dev
```
Open **`http://localhost:3000`** in your browser.

### 4. Running all tests & checks
```powershell
# Backend lint + full test suite
backend\.venv\Scripts\ruff.exe check backend scripts
backend\.venv\Scripts\pytest.exe backend\tests -v

# Frontend tests, typecheck, lint, production build
cd frontend
npm run test
npm run typecheck
npm run lint
npm run build
```

---

## Model Benchmark Summary (Real Saved Metrics)

Evaluated chronologically on synthetic Indian tech YouTube creator timelines (`backend/artifacts/model_metrics.json`, cutoff `2026-10-12T12:00:00Z`, `308` training videos, `105` held-out test videos, strictly past-only rolling features):

| Metric | LightGBM (`P50` Likely) | Baseline (`Median Last 10 Videos`) |
| --- | ---: | ---: |
| **MAE (views)** | **53,251.07** (`+4.65%` better) | 55,847.54 |
| **MAPE** | **26.31%** | 29.80% |
| **RMSE (views)** | 96,848.43 | 95,092.15 |
| **Empirical P10–P90 Coverage** | **62.86%** | — |

---

## Honest Limitations

1. **Synthetic Demo Data & Fee Estimates:** The 18 channels and ~590+ chronological video records are deterministic synthetic data (`Demo data`) designed to demonstrate real planning failure modes (stagnant mega-channels, view-vs-engagement mismatches, and rising creators). Creator sponsorship prices are planning `estimate`s rather than live negotiated quotes.
2. **Real YouTube Ingestion Is Policy-Gated:** Live YouTube Data API v3 persistence for >30 days, derived-metric storage, and ML model training on creator videos without `videoTrainability` opt-in conflict with YouTube API Services Developer Policies ([docs/YOUTUBE_API_TERMS.md](docs/YOUTUBE_API_TERMS.md)). SpendSaathi blocks live storage/training by default until those conflicts are resolved.
3. **Quantile Interval Calibration & Spike Variance:** In small-sample time series (`~32–35` uploads per channel), empirical P10–P90 coverage on held-out videos is `62.86%` (narrower than a theoretical 80%), and rare viral spikes raise RMSE (`96.8K` vs `95.1K` baseline) even though MAE and MAPE improve.
4. **No Attribution, Sales, or Fraud Proof:** Views and engagement predictions do not translate automatically into product sales, link clicks, or financial ROI. Low engagement-to-view flags indicate patterns to inspect manually, never definitive proof of fake traffic.
5. **Single-Video Deliverable Granularity:** The MILP formulation currently models up to one sponsored integration per selected creator per plan (`x_i in {0, 1}`) rather than multi-video retainers or YouTube Shorts bundles.

---

## Demo Walkthrough

See [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) for the complete **3-minute timed demo script**.
