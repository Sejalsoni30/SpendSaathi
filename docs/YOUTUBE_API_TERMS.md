# YouTube API Services Terms Compliance Review

Before collecting or persisting live YouTube Data API v3 data in SpendSaathi, we reviewed the **YouTube API Services Developer Policies** (`developers.google.com/youtube/terms/developer-policies`) and **YouTube Video Third-Party Trainability API** documentation across three required areas:

## 1. Data Storage & Caching Limits
- **Policy Rule (Developer Policies III.E.4):** Public / non-authorized YouTube API metadata (video titles, view/like/comment counts, channel metadata) cannot be stored or cached indefinitely; cached non-statistical data must be deleted or refreshed within **30 calendar days**, and deleted/unavailable videos must be purged upon refresh.
- **Conflict with SpendSaathi:** A time-split ML training pipeline (`Step 3`) requires historical creator & video snapshots spanning >30 days to compute rolling trailing baselines and evaluate temporal generalization. Storing raw YouTube API snapshots beyond 30 calendar days without refreshing or holding an approved analytics/storage exemption conflicts with Section III.E.4.

## 2. Derived Data & Metrics
- **Policy Rule:** YouTube API Services Developer Policies prohibit API Clients from replacing API Data with similar, independently calculated data or using API Data to create new or derived data or metrics unless explicitly permitted (e.g., via written exemption/extension).
- **Conflict with SpendSaathi:** SpendSaathi computes derived features and creator diagnostics from historical video performance (such as engagement rates, trailing view medians, trend momentum, and reliability/variance bands). Computing and persisting derived metrics directly from YouTube Data API v3 payloads without explicit YouTube approval conflicts with the anti-derivation rules.

## 3. Machine Learning & AI Model Training
- **Policy Rule:** YouTube provides the **Video Third-Party Trainability API** (`videoTrainability.get`, querying `https://youtube.googleapis.com/youtube/v3/videoTrainability?id=VIDEO_ID`), reflecting each creator's YouTube Studio setting (*"Allow third-party companies to train AI models using my content"*). By default, third-party AI/ML training is **disabled** (`permitted: ["None"]`). Training ML models on YouTube API content/metadata without creator opt-in (`"All"` or explicit entity authorization) or platform permission is disallowed.
- **Conflict with SpendSaathi:** Training LightGBM quantile models (`Step 3`) on live YouTube channel/video API payloads for creators whose `videoTrainability` status is `None` (the platform default) directly conflicts with YouTube's AI/ML training restrictions.

## Mitigation in SpendSaathi
1. **Default Demo Mode (`SPENDSAATHI_DEMO_MODE=true`):** Uses curated synthetic Indian tech YouTube creator records labeled **`Demo data`** with sponsorship fees explicitly labeled as **`estimate`**. No YouTube API calls or policy-conflicted storage/training occur by default.
2. **Pre-Ingestion Compliance Gate (`Step 2`):** The YouTube collector exposes `check_terms_compliance()` and halts before storing real creator data for derived metrics or model training unless explicit creator trainability opt-in and policy acknowledgements are verified, reporting all three conflicts upfront.
