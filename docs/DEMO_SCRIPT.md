# SpendSaathi — Three-Minute Demo Script

Run the backend and frontend in **keyless Demo mode** (`SPENDSAATHI_DEMO_MODE=true`, no `LLM_API_KEY` or `YOUTUBE_API_KEY` needed) before starting:

- Backend: `http://localhost:8000`
- Frontend: `http://localhost:3000`

---

## 0:00 – 0:30 · Problem & Single-Sentence Goal (Home `/`)
- **Say:** *"Brands pay tech creators before knowing if content will actually perform—mega-subscriber counts mask cooling views, high sponsor saturation, or uneven engagement spikes, while rising creators get overlooked. SpendSaathi turns a plain-English goal and rupee budget into an auditable allocation plan."*
- **Do:** On **Home (`/`)**, click the first example prompt (or leave it pre-filled):
  > *"Launch our new flagship 5G smartphone camera across Indian tech YouTube creators in Hindi and Hinglish with a ₹10,00,000 budget, keeping steady reach and backing rising creators."*
- **Click:** **Build Sponsorship Plan**.

## 0:30 – 1:15 · Inspecting the ₹10,00,000 Plan (`/plans/[id]`)
- **Say:** *"Every number here comes from SQLite, our LightGBM quantile model, and PuLP—not an LLM. Notice the top bar: ₹10,00,000 budget, 10% reserve held back so spend + reserve never exceeds budget, and at least 25% of spend committed to rising Indian tech creators. All synthetic channels are labeled Demo data and fees are labeled estimates."*
- **Do:**
  1. Point to the **Low / Likely / High** view range bars on backed creators (such as *PixelBazaar Labs*, *KiranByte Rising*, *TamilTech Pulse*).
  2. Scroll briefly to **"What Was Given Up (Trade-offs)"** and **"What Could Prove This Plan Wrong"**.
  3. In the chat box, click **`Why not Aarav Gadgets Hindi?`** (or type it).
- **Show:** The co-pilot explains cleanly from the optimiser & data why the 2.85M-subscriber channel was skipped (*₹4,20,000 fee estimate exceeds the 35% single-creator cap of ₹3,50,000, cooling view trend, and higher CPV*), along with the swap trade-off.

## 1:15 – 2:00 · Conversational Budget Cut & Before/After Diff
- **Say:** *"Now suppose finance cuts the campaign budget from ₹10,00,000 to ₹6,00,000."*
- **Do:** In the chat input, type or click **`Cut the budget to ₹6,00,000`** and hit **Send**.
- **Show:**
  1. The inline **Before / After Diff** card showing Budget `₹10,00,000 → ₹6,00,000`, Spend change, Likely Views delta, and exact `+ Added` / `− Dropped` creators.
  2. Verify the top KPI bar still holds a 10% reserve (`₹60,000`) and `Spend + Reserve ≤ ₹6,00,000`.
  3. Click **Lock** on a rising creator (or type `Lock KiranByte Rising`) to show live constraint re-optimisation.

## 2:00 – 2:35 · Creator Detail, Compare & Model Accuracy
- **Do:**
  1. Click a creator's name to open **Creator Detail (`/creators/[id]`)** — show the historical upload chart (sponsored amber dots vs organic green dots) and cautious risk notes (*never claiming certain fraud*).
  2. Open **Compare (`/compare`)** — show 4 pinned creators side by side comparing fee estimates, subscribers, and CPV.
  3. Open **Accuracy (`/accuracy`)** — highlight the chronological time split (`cutoff 2026-10-12`, 308 train / 105 test rows), LightGBM vs **Median of Last 10 Videos** MAE (`53,251` vs `55,848` views), and the **YouTube API Terms Compliance Gate** explaining why real-data storage (>30 days), derived metrics, and ML training (`videoTrainability` default `None`) are blocked until policy conflicts are resolved.

## 2:35 – 3:00 · ASCI Disclosure Reminder, Approval & Export
- **Do:** Return to `/plans/[id]`. Point out the **ASCI Advertising-Disclosure Reminder** (`#Ad`/`#Sponsored`, verbal disclosure in first 10s, on-screen overlay, first 2 lines of description).
- Check the ASCI acknowledgment box, click **Approve Sponsorship Plan**, and click **Export CSV** to download the auditable creator plan.
- **Close:** *"SpendSaathi keeps human judgment in charge: transparent predictions, strict rupee constraints, and clear disclaimers—no fake ROI or sales promises."*
