# SpendSaathi: build end to end

Act as a senior full-stack and ML engineer.
Repository: https://github.com/Sejalsoni30/SpendSaathi.git

## Problem
Brands pay creators before knowing whether content will work. Follower counts
mislead, trends expire, numbers may be inflated, and rising creators are missed.

## Product
A co-pilot that turns a goal and budget (example ₹10,00,000), written in one or
two sentences without forms or filters, into a plan the manager can question,
change and approve. It must:
- predict creator performance with a model we train
- say whom to back, how much to spend and what views or engagement to expect
- show why, what was given up and what could prove the plan wrong
- answer "Why not this creator?" and "Cut the budget to ₹6,00,000"

## Stack
Next.js, TypeScript, Tailwind; FastAPI; SQLite; LightGBM; PuLP.
LLM key from an environment variable, backend only.

## Rules
- The LLM only interprets and explains. All numbers come from data, the model
  or the optimiser.
- Start with Indian tech YouTube creators.
- Label synthetic data "Demo data" and creator fees as estimates.
- Check current YouTube API terms on storage, derived metrics and model
  training; report conflicts before using real data.
- Do not claim sales, ROI or certain fraud detection.
- No secrets in Git. Never overwrite existing work or force push.

## Steps
Do these in order. After each step: run its tests, check staged files for
secrets, commit, push, and report the commit hash. Continue only if tests and
push succeed; otherwise stop and tell me why.

1. Setup: inspect the repo, then add structure, README, .gitignore,
   .env.example and save this brief as SPEC.md.
   Commit: "chore: project setup"
2. Data: database schema, demo data and YouTube collector.
   Commit: "feat: data layer"
3. Model: predict low, likely and high views using only past information,
   split by time, compare with median of last 10 videos, save real metrics.
   Commit: "feat: prediction model"
4. Optimiser: budget allocation with creator caps, reserve, rising-creator
   share, lock and remove. Spend plus reserve must never exceed budget.
   Commit: "feat: budget optimiser"
5. API: goal reading, plan create and update, creator detail, accuracy, CSV
   export and a demo mode without keys.
   Commit: "feat: backend API"
6. UI: Home, Plan workspace, Creator detail, Compare and Accuracy screens,
   responsive, light and dark, Indian rupee formatting, loading and error states.
   Commit: "feat: web interface"
7. Chat: questions and edits with before/after differences, approval and an
   ASCI advertising-disclosure reminder.
   Commit: "feat: conversational editing"
8. Finish: full tests, demo without API keys, setup guide, limitations and a
   three-minute demo script.
   Commit: "docs: final testing and demo guide"
