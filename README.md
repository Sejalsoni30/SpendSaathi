# SpendSaathi

A creator-sponsorship planning co-pilot that turns a plain-English campaign goal and INR budget (for example, `₹10,00,000`) into an auditable creator allocation plan backed by a trained LightGBM prediction model and a PuLP budget optimiser.

> **Important Scope & Guardrails**
> - Starts with **Indian tech YouTube creators**.
> - Synthetic records are explicitly labeled **"Demo data"**, and creator pricing is labeled as an **estimate**.
> - **All numbers come from data, the LightGBM model, or the PuLP optimiser.** Any optional LLM only parses natural-language goals/questions and explains computed results.
> - **Does not claim** guaranteed sales, financial ROI, or certain fraud detection.
> - See [docs/YOUTUBE_API_TERMS.md](docs/YOUTUBE_API_TERMS.md) for current YouTube API Services policy conflicts checked prior to real-data ingestion.

## Repository Structure

```text
SpendSaathi/
├── SPEC.md                    # Original product brief and step-by-step spec
├── README.md                  # Project overview and setup instructions
├── .env.example               # Environment variable template (backend-only keys)
├── .gitignore                 # Ignore rules for secrets, venvs, databases, builds
├── docs/
│   └── YOUTUBE_API_TERMS.md   # YouTube API Terms review (storage, derived metrics, ML)
├── scripts/
│   └── check_secrets.py       # Staged-file secret scanner run before commits
├── backend/
│   ├── requirements.txt       # Python dependencies (FastAPI, LightGBM, PuLP, etc.)
│   ├── pyproject.toml         # Pytest & Ruff configuration
│   ├── app/
│   │   ├── config.py          # Backend environment configuration
│   │   ├── data/              # SQLite schema, demo dataset, terms-gated YouTube collector
│   │   ├── ml/                # Time-split feature engineering & LightGBM quantile model
│   │   ├── optimiser/         # PuLP MILP budget allocator & constraints
│   │   ├── llm/               # Optional backend-only goal parser & narrative explainer
│   │   └── api/               # FastAPI endpoints & CSV export
│   └── tests/                 # Backend unit & integration tests
└── frontend/
    └── README.md              # Next.js + TypeScript + Tailwind app (built in Step 6)
```

## Quick Start (Step 1 Setup)

```powershell
# Backend environment
python -m venv backend\.venv
backend\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt

# Run tests
backend\.venv\Scripts\pytest backend\tests
```
