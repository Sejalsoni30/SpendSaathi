import rawSnapshot from "../data/offlineDemoSnapshot.json" with { type: "json" };
import { formatCompactViews, formatINR } from "./format.ts";
import type {
  AccuracyReport,
  AsciReminder,
  ChatResponse,
  CreatorChangeEntry,
  CreatorCheckpoint,
  CreatorDetailResponse,
  CreatorPredictionItem,
  ExcludedCreatorReason,
  PlanDiff,
  PlanPayload,
  PlanRecord,
  PlanSummaryRow,
  YouTubeTermsReport,
} from "./types.ts";

interface OfflineSnapshot {
  generated_from: string;
  creators: CreatorPredictionItem[];
  creator_details: Record<string, CreatorDetailResponse>;
  accuracy: AccuracyReport;
  youtube_terms: YouTubeTermsReport;
  asci_reminder: AsciReminder;
  disclaimers: string[];
}

const snapshot = rawSnapshot as unknown as OfflineSnapshot;
const STORAGE_KEY = "spendsaathi-offline-plans-v1";
const memoryStore = new Map<string, PlanRecord>();

export const EXAMPLE_CAMPAIGN_GOAL =
  "Launch our new flagship 5G smartphone camera across Indian tech YouTube creators in Hindi and Hinglish with a ₹10,00,000 budget, keeping steady reach and backing rising creators.";

const NICHE_KEYWORDS: Record<string, string[]> = {
  smartphones: ["smartphone", "phone", "mobile", "5g", "camera", "flagship", "android"],
  laptops_pc: ["laptop", "pc", "desktop", "workstation", "gaming", "gpu", "macbook"],
  ai_coding: ["ai", "coding", "developer", "dev", "saas", "software", "programming", "llm"],
  budget_gadgets: ["budget", "affordable", "value", "student", "students", "under 20", "under 25", "accessories"],
  audio_wearables: ["audio", "earbuds", "tws", "headphone", "headphones", "smartwatch", "wearable", "watch"],
  tech_explainers: ["explainer", "chip", "semiconductor", "launch", "awareness", "general tech"],
};

const LANGUAGE_KEYWORDS: Record<string, string[]> = {
  Hindi: ["hindi"],
  Hinglish: ["hinglish"],
  English: ["english"],
  Tamil: ["tamil", "chennai", "tamilnadu"],
  Telugu: ["telugu", "hyderabad", "andhra", "telangana"],
};

function readPlansMap(): Map<string, PlanRecord> {
  if (typeof window === "undefined") {
    return memoryStore;
  }
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return new Map();
    const arr = JSON.parse(raw) as PlanRecord[];
    return new Map(arr.map((p) => [p.plan_id, p]));
  } catch {
    return new Map();
  }
}

function writePlansMap(map: Map<string, PlanRecord>): void {
  if (typeof window === "undefined") {
    memoryStore.clear();
    for (const [k, v] of map.entries()) {
      memoryStore.set(k, v);
    }
    return;
  }
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify([...map.values()]));
  } catch {
    // Ignore storage quota errors
  }
}

export function parseInrAmountOffline(text: string): number | null {
  const cleaned = text
    .toLowerCase()
    .replace(/,/g, "")
    .replace(/₹/g, " ")
    .replace(/rs\./g, " ")
    .replace(/\brs\b/g, " ");

  const cr = cleaned.match(/(\d+(?:\.\d+)?)\s*(?:crore|crores|cr)\b/);
  if (cr) return Math.max(10_000, Math.round(Number(cr[1]) * 10_000_000));

  const lakh = cleaned.match(/(\d+(?:\.\d+)?)\s*(?:lakhs|lakh|lacs|lac|l)\b/);
  if (lakh) return Math.max(10_000, Math.round(Number(lakh[1]) * 100_000));

  const k = cleaned.match(/(\d+(?:\.\d+)?)\s*k\b/);
  if (k) {
    const val = Number(k[1]) * 1_000;
    if (val >= 20_000) return Math.round(val);
  }

  const matches = cleaned.matchAll(/\b(\d{5,9})\b/g);
  for (const m of matches) {
    const num = Number(m[1]);
    if (num >= 25_000) return num;
  }
  return null;
}

function matchKeywords(textLower: string, table: Record<string, string[]>): string[] {
  const hits: string[] = [];
  for (const [key, words] of Object.entries(table)) {
    if (words.some((w) => new RegExp(`\\b${w}\\b`, "i").test(textLower))) {
      hits.push(key);
    }
  }
  return hits;
}

export function parseGoalOffline(goalText: string) {
  const lower = goalText.toLowerCase();
  const budget_inr = parseInrAmountOffline(goalText) ?? 1_000_000;
  const target_niches = matchKeywords(lower, NICHE_KEYWORDS);
  const target_languages = matchKeywords(lower, LANGUAGE_KEYWORDS);
  let risk_aversion = 0.45;
  if (/(safe|conservative|low risk|steady|consistent)/.test(lower)) {
    risk_aversion = 0.65;
  } else if (/(aggressive|experimental|max reach|high upside)/.test(lower)) {
    risk_aversion = 0.25;
  }
  return {
    goal_text: goalText.trim(),
    budget_inr,
    target_niches,
    target_languages,
    target_tags: [] as string[],
    reserve_pct: 0.1,
    max_creator_share_pct: 0.35,
    min_rising_share_pct: 0.25,
    risk_aversion,
    parser_mode: "offline_template_fallback",
    interpretation_notes: [
      "Running on saved offline Demo data and deterministic template rules (no backend/LLM required).",
    ],
  };
}

interface OfflineOptConstraints {
  budget_inr: number;
  reserve_pct: number;
  max_creator_share_pct: number;
  min_rising_share_pct: number;
  locked_creator_ids: number[];
  removed_creator_ids: number[];
  target_niches: string[];
  target_languages: string[];
  risk_aversion: number;
}

function scoreCreator(
  c: CreatorPredictionItem,
  constraints: OfflineOptConstraints
): { utility: number; fitReasons: string[] } {
  let mult = 1.0;
  const fitReasons: string[] = [];
  if (constraints.target_niches.length > 0) {
    if (constraints.target_niches.includes(c.niche)) {
      mult += 0.28;
      fitReasons.push(`Direct niche match (${c.niche.replace(/_/g, " ")}).`);
    } else {
      mult -= 0.08;
    }
  }
  if (constraints.target_languages.length > 0) {
    if (constraints.target_languages.includes(c.language)) {
      mult += 0.16;
      fitReasons.push(`Target language match (${c.language}).`);
    } else {
      mult -= 0.05;
    }
  }
  mult = Math.max(0.65, mult);
  const eng = c.predicted_likely_views * c.predicted_engagement_rate;
  const riskDisc = Math.max(0.35, 1.0 - constraints.risk_aversion * c.risk_score);
  const basePerf = 0.72 * c.predicted_likely_views + 0.28 * c.predicted_low_views + 5.0 * eng;
  return { utility: basePerf * mult * riskDisc, fitReasons };
}

function buildCheckpointOffline(c: CreatorPredictionItem): CreatorCheckpoint {
  const minViews = c.predicted_low_views;
  const likelyViews = c.predicted_likely_views;
  const minEngPct = (c.predicted_engagement_rate * 0.7 * 100).toFixed(2);
  if (c.risk_flags.length > 0) {
    return {
      creator_id: c.id,
      creator_name: c.name,
      format_tier: c.allocation_tier ?? "dedicated",
      risk_level: "elevated",
      checkpoint_title: "Verify engagement authenticity & sponsor spacing",
      pre_booking_check: `${c.risk_flags[0]} Inspect comments on last 3 uploads before deposit.`,
      early_signal_to_watch: `Plan assumption weakens if 7-day views fall below P10 floor (${minViews.toLocaleString("en-IN")} views vs. ${likelyViews.toLocaleString("en-IN")} likely) or engagement drops below ${minEngPct}%.`,
    };
  }
  if (c.is_rising) {
    return {
      creator_id: c.id,
      creator_name: c.name,
      format_tier: c.allocation_tier ?? "dedicated",
      risk_level: "moderate",
      checkpoint_title: "Confirm sustained rising momentum",
      pre_booking_check:
        "Verify recent view growth spans >=3 topics rather than a single viral upload, and lock clear deliverable timing.",
      early_signal_to_watch: `Plan assumption weakens if 7-day views fall below P10 floor (${minViews.toLocaleString("en-IN")} views vs. ${likelyViews.toLocaleString("en-IN")} likely) or engagement drops below ${minEngPct}%.`,
    };
  }
  if (c.allocation_tier === "integration_reduced") {
    return {
      creator_id: c.id,
      creator_name: c.name,
      format_tier: "integration_reduced",
      risk_level: "moderate",
      checkpoint_title: "Confirm 60s integration placement & hook",
      pre_booking_check:
        "Reduced from full dedicated video to 60s integration (60% fee estimate); ensure integration sits in the first 3 minutes.",
      early_signal_to_watch: `Plan assumption weakens if 7-day views fall below P10 floor (${minViews.toLocaleString("en-IN")} views vs. ${likelyViews.toLocaleString("en-IN")} likely) or engagement drops below ${minEngPct}%.`,
    };
  }
  return {
    creator_id: c.id,
    creator_name: c.name,
    format_tier: "dedicated",
    risk_level: "standard",
    checkpoint_title: "Confirm topic fit & sponsored retention",
    pre_booking_check: `Match deliverable angle to creator's top-performing format (${c.niche.replace(/_/g, " ")}) and avoid heavy back-to-back sponsor weeks.`,
    early_signal_to_watch: `Plan assumption weakens if 7-day views fall below P10 floor (${minViews.toLocaleString("en-IN")} views vs. ${likelyViews.toLocaleString("en-IN")} likely) or engagement drops below ${minEngPct}%.`,
  };
}

export function optimiseOffline(constraints: OfflineOptConstraints): PlanPayload {
  const reserve_inr = Math.round(constraints.budget_inr * constraints.reserve_pct);
  const investable_budget_inr = constraints.budget_inr - reserve_inr;
  const creator_cap_inr = Math.round(constraints.budget_inr * constraints.max_creator_share_pct);
  const lockedSet = new Set(constraints.locked_creator_ids);
  const removedSet = new Set(constraints.removed_creator_ids);

  const byId = new Map(snapshot.creators.map((c) => [c.id, c]));
  let minLockedSpend = 0;
  for (const cid of lockedSet) {
    if (removedSet.has(cid)) {
      throw new Error(`Creator ${cid} cannot be both locked and removed.`);
    }
    const c = byId.get(cid);
    if (!c) throw new Error(`Locked creator ${cid} not found.`);
    if (c.estimated_fee_inr > creator_cap_inr) {
      throw new Error(
        `Locked creator ${c.name} (estimated fee ${formatINR(c.estimated_fee_inr)}) exceeds single-creator cap ${formatINR(creator_cap_inr)}.`
      );
    }
    minLockedSpend += Math.max(10_000, Math.round((c.estimated_fee_inr * 0.6) / 1000) * 1000);
  }
  if (minLockedSpend > investable_budget_inr) {
    throw new Error(
      `Locked creator minimum fees (${formatINR(minLockedSpend)}) exceed investable budget ${formatINR(investable_budget_inr)}.`
    );
  }

  interface CandidateOpt {
    creator: CreatorPredictionItem;
    utility: number;
    fitReasons: string[];
    fullFee: number;
    liteFee: number;
    isLocked: boolean;
  }

  const eligible: CandidateOpt[] = [];
  for (const c of snapshot.creators) {
    if (removedSet.has(c.id) || c.estimated_fee_inr > creator_cap_inr) continue;
    const { utility, fitReasons } = scoreCreator(c, constraints);
    eligible.push({
      creator: c,
      utility,
      fitReasons,
      fullFee: c.estimated_fee_inr,
      liteFee: Math.max(10_000, Math.round((c.estimated_fee_inr * 0.6) / 1000) * 1000),
      isLocked: lockedSet.has(c.id),
    });
  }

  // Order by utility/fee descending for fast exact branch-and-bound
  eligible.sort((a, b) => b.utility / b.fullFee - a.utility / a.fullFee);

  const n = eligible.length;
  const suffixMaxUtil = new Array<number>(n + 1).fill(0);
  const suffixMaxRisingFee = new Array<number>(n + 1).fill(0);
  for (let i = n - 1; i >= 0; i--) {
    suffixMaxUtil[i] = suffixMaxUtil[i + 1] + eligible[i].utility;
    suffixMaxRisingFee[i] =
      suffixMaxRisingFee[i + 1] + (eligible[i].creator.is_rising ? eligible[i].fullFee : 0);
  }

  // Mode per eligible item: 0=none, 1=lite, 2=full
  let bestObj = -1;
  let bestChoices = new Array<number>(n).fill(0);
  const current = new Array<number>(n).fill(0);
  const r = constraints.min_rising_share_pct;

  function dfs(idx: number, spend: number, risingSpend: number, obj: number): void {
    if (spend > investable_budget_inr) return;
    if (obj + suffixMaxUtil[idx] <= bestObj) return;
    // Necessary rising feasibility check
    if (r > 0 && risingSpend + suffixMaxRisingFee[idx] < r * spend - 1e-6) return;

    if (idx === n) {
      if (spend === 0 || risingSpend >= r * spend - 1e-6) {
        if (obj > bestObj) {
          bestObj = obj;
          bestChoices = [...current];
        }
      }
      return;
    }

    const item = eligible[idx];
    // Try Dedicated (2)
    current[idx] = 2;
    dfs(
      idx + 1,
      spend + item.fullFee,
      risingSpend + (item.creator.is_rising ? item.fullFee : 0),
      obj + item.utility
    );

    // Try Reduced 60s Integration (1)
    current[idx] = 1;
    dfs(
      idx + 1,
      spend + item.liteFee,
      risingSpend + (item.creator.is_rising ? item.liteFee : 0),
      obj + 0.57 * item.utility
    );

    // Try Skip (0) unless locked
    if (!item.isLocked) {
      current[idx] = 0;
      dfs(idx + 1, spend, risingSpend, obj);
    }
    current[idx] = 0;
  }

  dfs(0, 0, 0, 0);
  if (bestObj < 0) {
    throw new Error("No feasible offline allocation satisfies all constraints.");
  }

  const chosenMap = new Map<number, { tier: "dedicated" | "integration_reduced"; alloc: number; fitReasons: string[]; utility: number }>();
  for (let i = 0; i < n; i++) {
    const mode = bestChoices[i];
    if (mode === 2) {
      chosenMap.set(eligible[i].creator.id, {
        tier: "dedicated",
        alloc: eligible[i].fullFee,
        fitReasons: eligible[i].fitReasons,
        utility: eligible[i].utility,
      });
    } else if (mode === 1) {
      chosenMap.set(eligible[i].creator.id, {
        tier: "integration_reduced",
        alloc: eligible[i].liteFee,
        fitReasons: eligible[i].fitReasons,
        utility: eligible[i].utility,
      });
    }
  }

  const selected_creators: CreatorPredictionItem[] = [];
  const excludedBase: CreatorPredictionItem[] = [];

  for (const c of snapshot.creators) {
    const picked = chosenMap.get(c.id);
    if (picked) {
      const scale = picked.tier === "dedicated" ? 1.0 : 0.58;
      const low = Math.round(c.predicted_low_views * scale);
      const likely = Math.round(c.predicted_likely_views * scale);
      const high = Math.round(c.predicted_high_views * scale);
      selected_creators.push({
        ...c,
        utility_score: picked.utility,
        goal_fit_reasons: picked.fitReasons,
        is_locked: lockedSet.has(c.id),
        is_removed: false,
        allocation_tier: picked.tier,
        allocation_label: picked.tier === "dedicated" ? "Dedicated video" : "60s Integration (reduced)",
        allocated_inr: picked.alloc,
        predicted_low_views: low,
        predicted_likely_views: likely,
        predicted_high_views: high,
        cpv_likely_inr: Number((picked.alloc / Math.max(1, likely)).toFixed(2)),
        expected_engagements: Math.round(likely * c.predicted_engagement_rate),
      });
    } else {
      excludedBase.push(c);
    }
  }

  selected_creators.sort((a, b) => (b.allocated_inr ?? 0) - (a.allocated_inr ?? 0));

  const allocated_spend_inr = selected_creators.reduce((sum, c) => sum + (c.allocated_inr ?? 0), 0);
  const actual_rising_spend_inr = selected_creators
    .filter((c) => c.is_rising)
    .reduce((sum, c) => sum + (c.allocated_inr ?? 0), 0);
  const actual_rising_share_pct =
    allocated_spend_inr > 0 ? Number((actual_rising_spend_inr / allocated_spend_inr).toFixed(4)) : 0;
  const unallocated_inr = investable_budget_inr - allocated_spend_inr;
  const total_predicted_low_views = selected_creators.reduce((s, c) => s + c.predicted_low_views, 0);
  const total_predicted_likely_views = selected_creators.reduce((s, c) => s + c.predicted_likely_views, 0);
  const total_predicted_high_views = selected_creators.reduce((s, c) => s + c.predicted_high_views, 0);
  const total_expected_engagements = selected_creators.reduce((s, c) => s + (c.expected_engagements ?? 0), 0);
  const blended_cpv_inr =
    allocated_spend_inr > 0
      ? Number((allocated_spend_inr / Math.max(1, total_predicted_likely_views)).toFixed(2))
      : 0;

  const avgCpv = blended_cpv_inr > 0 ? blended_cpv_inr : 999;
  const excluded_creators: ExcludedCreatorReason[] = excludedBase.map((item) => {
    const reasons: string[] = [];
    if (removedSet.has(item.id)) reasons.push("Excluded by your remove constraint.");
    if (item.estimated_fee_inr > creator_cap_inr) {
      reasons.push(
        `Estimated fee ${formatINR(item.estimated_fee_inr)} exceeds the ${Math.round(constraints.max_creator_share_pct * 100)}% single-creator cap (${formatINR(creator_cap_inr)}).`
      );
    } else if (item.estimated_fee_inr > investable_budget_inr) {
      reasons.push(
        `Estimated fee ${formatINR(item.estimated_fee_inr)} exceeds the investable budget ${formatINR(investable_budget_inr)}.`
      );
    }
    if (item.cpv_likely_inr > avgCpv * 1.15) {
      reasons.push(
        `Higher cost per expected view (₹${item.cpv_likely_inr.toFixed(2)}/view vs. plan blend ₹${avgCpv.toFixed(2)}/view).`
      );
    }
    if (item.risk_flags.length > 0) reasons.push(item.risk_flags[0]);
    if (reasons.length === 0) {
      reasons.push("Outranked on risk-adjusted views per rupee or displaced by rising-creator share floor.");
    }

    const displaced: string[] = [];
    let running = 0;
    for (const s of [...selected_creators].sort(
      (a, b) => (a.utility_score ?? 0) / Math.max(1, a.allocated_inr ?? 1) - (b.utility_score ?? 0) / Math.max(1, b.allocated_inr ?? 1)
    )) {
      if (running >= item.estimated_fee_inr) break;
      if (!s.is_locked) {
        displaced.push(s.name);
        running += s.allocated_inr ?? 0;
      }
    }

    return {
      creator_id: item.id,
      name: item.name,
      handle: item.handle,
      subscribers: item.subscribers,
      estimated_fee_inr: item.estimated_fee_inr,
      fee_label: item.fee_label,
      is_rising: item.is_rising,
      predicted_likely_views: item.predicted_likely_views,
      cpv_likely_inr: item.cpv_likely_inr,
      risk_score: item.risk_score,
      reasons,
      swap_tradeoff_note: `Adding ${item.name} (${formatINR(item.estimated_fee_inr)} estimate) would require dropping or displacing ~${formatINR(item.estimated_fee_inr)} of backed creators (${displaced.join(", ") || "budget or cap constraints"}).`,
    };
  });

  const highSubSkipped = [...excluded_creators]
    .filter((e) => !e.is_rising)
    .sort((a, b) => b.subscribers - a.subscribers)
    .slice(0, 3);

  const tradeoffs: string[] = [
    `Held ${formatINR(reserve_inr)} (${Math.round(constraints.reserve_pct * 100)}%) in reserve instead of committing 100% upfront.`,
  ];
  if (unallocated_inr > 0) {
    tradeoffs.push(
      `Left ${formatINR(unallocated_inr)} unallocated because no remaining eligible creator fit cleanly inside constraints.`
    );
  }
  for (const alt of highSubSkipped) {
    tradeoffs.push(
      `Skipped ${alt.name} (${alt.subscribers.toLocaleString("en-IN")} subs, ${formatINR(alt.estimated_fee_inr)} est.): ${alt.reasons[0]}`
    );
  }

  const risks_to_plan: string[] = [
    `Downside scenario: if backed creators hit P10 outcomes simultaneously, total views could fall to ${total_predicted_low_views.toLocaleString("en-IN")} (vs. ${total_predicted_likely_views.toLocaleString("en-IN")} likely and ${total_predicted_high_views.toLocaleString("en-IN")} P90 upside).`,
    "All creator fees are estimates; final negotiated deliverables or integration format can shift CPV.",
    "Predictions reflect historical view/engagement patterns only — SpendSaathi does not forecast product sales, conversions, or ROI.",
  ];

  const creator_checkpoints = selected_creators.map(buildCheckpointOffline);

  return {
    budget_inr: constraints.budget_inr,
    reserve_inr,
    investable_budget_inr,
    allocated_spend_inr,
    unallocated_inr,
    spend_plus_reserve_inr: allocated_spend_inr + reserve_inr,
    creator_cap_inr,
    max_creator_share_pct: constraints.max_creator_share_pct,
    min_rising_share_pct: constraints.min_rising_share_pct,
    actual_rising_spend_inr,
    actual_rising_share_pct,
    total_predicted_low_views,
    total_predicted_likely_views,
    total_predicted_high_views,
    total_expected_engagements,
    blended_cpv_inr,
    selected_creators,
    excluded_creators,
    tradeoffs,
    risks_to_plan,
    creator_checkpoints,
    data_label: "Demo data",
    fee_label: "estimate",
    solver: "Offline Fallback Exact Branch-and-Bound",
  };
}

export function computeDiffOffline(prevPlan: PlanPayload, nextPlan: PlanPayload): PlanDiff {
  const prevMap = new Map(prevPlan.selected_creators.map((c) => [c.id, c]));
  const nextMap = new Map(nextPlan.selected_creators.map((c) => [c.id, c]));

  const kept_creators: CreatorChangeEntry[] = [];
  const reduced_creators: CreatorChangeEntry[] = [];
  const expanded_creators: CreatorChangeEntry[] = [];

  for (const [cid, prevC] of prevMap.entries()) {
    const nextC = nextMap.get(cid);
    if (!nextC) continue;
    const prevAlloc = prevC.allocated_inr ?? prevC.estimated_fee_inr;
    const nextAlloc = nextC.allocated_inr ?? nextC.estimated_fee_inr;
    const entry: CreatorChangeEntry = {
      creator_id: cid,
      name: nextC.name,
      allocated_before_inr: prevAlloc,
      allocated_after_inr: nextAlloc,
      delta_inr: nextAlloc - prevAlloc,
      tier_before: prevC.allocation_label ?? "Dedicated video",
      tier_after: nextC.allocation_label ?? "Dedicated video",
      likely_views_before: prevC.predicted_likely_views,
      likely_views_after: nextC.predicted_likely_views,
    };
    if (nextAlloc < prevAlloc) reduced_creators.push(entry);
    else if (nextAlloc > prevAlloc) expanded_creators.push(entry);
    else kept_creators.push(entry);
  }

  const added_creators = nextPlan.selected_creators
    .filter((c) => !prevMap.has(c.id))
    .map((c) => ({
      creator_id: c.id,
      name: c.name,
      allocated_inr: c.allocated_inr ?? c.estimated_fee_inr,
      tier_after: c.allocation_label ?? "Dedicated video",
      predicted_likely_views: c.predicted_likely_views,
    }));

  const dropped_creators = prevPlan.selected_creators
    .filter((c) => !nextMap.has(c.id))
    .map((c) => ({
      creator_id: c.id,
      name: c.name,
      allocated_inr: c.allocated_inr ?? c.estimated_fee_inr,
      tier_before: c.allocation_label ?? "Dedicated video",
      predicted_likely_views: c.predicted_likely_views,
    }));

  return {
    budget_before_inr: prevPlan.budget_inr,
    budget_after_inr: nextPlan.budget_inr,
    budget_delta_inr: nextPlan.budget_inr - prevPlan.budget_inr,
    allocated_spend_before_inr: prevPlan.allocated_spend_inr,
    allocated_spend_after_inr: nextPlan.allocated_spend_inr,
    allocated_spend_delta_inr: nextPlan.allocated_spend_inr - prevPlan.allocated_spend_inr,
    reserve_before_inr: prevPlan.reserve_inr,
    reserve_after_inr: nextPlan.reserve_inr,
    likely_views_before: prevPlan.total_predicted_likely_views,
    likely_views_after: nextPlan.total_predicted_likely_views,
    likely_views_delta:
      nextPlan.total_predicted_likely_views - prevPlan.total_predicted_likely_views,
    creators_before_count: prevPlan.selected_creators.length,
    creators_after_count: nextPlan.selected_creators.length,
    kept_creators,
    reduced_creators,
    expanded_creators,
    added_creators,
    dropped_creators,
  };
}

function buildNarrativeOffline(plan: PlanPayload): string {
  const risingCount = plan.selected_creators.filter((c) => c.is_rising).length;
  const leads = plan.selected_creators
    .slice(0, 3)
    .map((c) => c.name)
    .join(", ");
  return `Allocated ${formatINR(plan.allocated_spend_inr)} across ${plan.selected_creators.length} Indian tech YouTube creators (${risingCount} rising creator(s), ${(plan.actual_rising_share_pct * 100).toFixed(1)}% of spend) while holding ${formatINR(plan.reserve_inr)} in reserve within your ${formatINR(plan.budget_inr)} budget. Lead picks: ${leads || "none"}. Expected reach: ${plan.total_predicted_low_views.toLocaleString("en-IN")} low / ${plan.total_predicted_likely_views.toLocaleString("en-IN")} likely / ${plan.total_predicted_high_views.toLocaleString("en-IN")} high views (Demo data · offline template fallback).`;
}

export function offlineCreatePlan(body: {
  goal_text: string;
  budget_inr?: number;
  reserve_pct?: number;
  max_creator_share_pct?: number;
  min_rising_share_pct?: number;
}): PlanRecord {
  const parsed = parseGoalOffline(body.goal_text);
  const budget_inr = body.budget_inr ?? parsed.budget_inr;
  const reserve_pct = body.reserve_pct ?? parsed.reserve_pct;
  const max_creator_share_pct = body.max_creator_share_pct ?? parsed.max_creator_share_pct;
  const min_rising_share_pct = body.min_rising_share_pct ?? parsed.min_rising_share_pct;

  const plan = optimiseOffline({
    budget_inr,
    reserve_pct,
    max_creator_share_pct,
    min_rising_share_pct,
    locked_creator_ids: [],
    removed_creator_ids: [],
    target_niches: parsed.target_niches,
    target_languages: parsed.target_languages,
    risk_aversion: parsed.risk_aversion,
  });

  const now = new Date().toISOString();
  const plan_id = `offline_${Math.random().toString(36).slice(2, 10)}`;
  const record: PlanRecord = {
    plan_id,
    status: "draft",
    created_at: now,
    updated_at: now,
    goal_text: body.goal_text,
    parsed_goal: {
      ...parsed,
      budget_inr,
      reserve_pct,
      max_creator_share_pct,
      min_rising_share_pct,
      locked_creator_ids: [],
      removed_creator_ids: [],
    },
    plan,
    narrative_explanation: buildNarrativeOffline(plan),
    disclaimers: snapshot.disclaimers,
    asci_reminder: snapshot.asci_reminder,
    approval: null,
    diff: null,
    revisions: [{ revision_no: 1, created_at: now, instruction: body.goal_text, diff: null }],
    messages: [],
    runtime_mode: "offline_fallback",
  };
  const map = readPlansMap();
  map.set(plan_id, record);
  writePlansMap(map);
  return record;
}

export function offlineListPlans(): { plans: PlanSummaryRow[] } {
  const map = readPlansMap();
  const plans = [...map.values()]
    .sort((a, b) => b.updated_at.localeCompare(a.updated_at))
    .map((r) => ({
      plan_id: r.plan_id,
      status: r.status,
      created_at: r.created_at,
      updated_at: r.updated_at,
      goal_text: r.goal_text,
      budget_inr: r.plan.budget_inr,
      reserve_inr: r.plan.reserve_inr,
      allocated_spend_inr: r.plan.allocated_spend_inr,
    }));
  return { plans };
}

export function offlineGetPlan(planId: string): PlanRecord {
  const existing = readPlansMap().get(planId);
  if (existing) {
    return { ...existing, runtime_mode: "offline_fallback" };
  }
  // If user visits a live plan URL while offline, synthesize an offline demo fallback plan
  return offlineCreatePlan({ goal_text: EXAMPLE_CAMPAIGN_GOAL });
}

export function offlineUpdatePlan(
  planId: string,
  body: {
    budget_inr?: number;
    reserve_pct?: number;
    max_creator_share_pct?: number;
    min_rising_share_pct?: number;
    lock_creator_id?: number;
    unlock_creator_id?: number;
    remove_creator_id?: number;
    restore_creator_id?: number;
    instruction?: string;
  }
): PlanRecord {
  const existing = offlineGetPlan(planId);
  const pg = existing.parsed_goal;
  const locked = new Set(pg.locked_creator_ids ?? []);
  const removed = new Set(pg.removed_creator_ids ?? []);

  if (body.lock_creator_id !== undefined) {
    locked.add(body.lock_creator_id);
    removed.delete(body.lock_creator_id);
  }
  if (body.unlock_creator_id !== undefined) locked.delete(body.unlock_creator_id);
  if (body.remove_creator_id !== undefined) {
    removed.add(body.remove_creator_id);
    locked.delete(body.remove_creator_id);
  }
  if (body.restore_creator_id !== undefined) removed.delete(body.restore_creator_id);

  const budget_inr = body.budget_inr ?? pg.budget_inr;
  const reserve_pct = body.reserve_pct ?? pg.reserve_pct;
  const max_creator_share_pct = body.max_creator_share_pct ?? pg.max_creator_share_pct;
  const min_rising_share_pct = body.min_rising_share_pct ?? pg.min_rising_share_pct;

  const nextPlan = optimiseOffline({
    budget_inr,
    reserve_pct,
    max_creator_share_pct,
    min_rising_share_pct,
    locked_creator_ids: [...locked],
    removed_creator_ids: [...removed],
    target_niches: pg.target_niches,
    target_languages: pg.target_languages,
    risk_aversion: pg.risk_aversion,
  });

  const diff = computeDiffOffline(existing.plan, nextPlan);
  const now = new Date().toISOString();
  const nextRecord: PlanRecord = {
    ...existing,
    status: "draft",
    approval: null,
    updated_at: now,
    parsed_goal: {
      ...pg,
      budget_inr,
      reserve_pct,
      max_creator_share_pct,
      min_rising_share_pct,
      locked_creator_ids: [...locked],
      removed_creator_ids: [...removed],
    },
    plan: nextPlan,
    narrative_explanation: buildNarrativeOffline(nextPlan),
    diff,
    revisions: [
      ...existing.revisions,
      {
        revision_no: existing.revisions.length + 1,
        created_at: now,
        instruction: body.instruction ?? "Constraint update",
        diff,
      },
    ],
    runtime_mode: "offline_fallback",
  };
  const map = readPlansMap();
  map.set(existing.plan_id, nextRecord);
  writePlansMap(map);
  return nextRecord;
}

export function offlineChat(planId: string, message: string): ChatResponse {
  const existing = offlineGetPlan(planId);
  const lower = message.toLowerCase();
  const now = new Date().toISOString();

  const matchedCreator = snapshot.creators.find((c) => {
    const tokens = c.name.toLowerCase().split(/\s+/).filter((t) => t.length >= 4);
    return (
      lower.includes(c.name.toLowerCase()) ||
      lower.includes(c.handle.toLowerCase().replace("@", "")) ||
      tokens.some((t) => !["tech", "hindi", "india", "gadgets", "guide", "labs", "rising", "budget"].includes(t) && lower.includes(t))
    );
  });

  let reply = "";
  let mutated = false;
  let diff: PlanDiff | null = null;
  let nextRecord = existing;

  const isWhy =
    lower.includes("why not") ||
    lower.includes("skipped") ||
    lower.includes("excluded") ||
    (Boolean(matchedCreator) && !/(lock|add|include|remove|drop|exclude|restore|unlock)/.test(lower));

  if (isWhy && matchedCreator) {
    const sel = existing.plan.selected_creators.find((c) => c.id === matchedCreator.id);
    const exc = existing.plan.excluded_creators.find((c) => c.creator_id === matchedCreator.id);
    if (sel) {
      reply = `${sel.name} is backed in this plan at ${formatINR(sel.allocated_inr ?? sel.estimated_fee_inr)} (${sel.allocation_label}). Likely forecast: ${sel.predicted_likely_views.toLocaleString("en-IN")} views.`;
    } else if (exc) {
      reply = `Why not ${exc.name} (${exc.subscribers.toLocaleString("en-IN")} subs, ${formatINR(exc.estimated_fee_inr)} fee estimate): ${exc.reasons.join(" ")} ${exc.swap_tradeoff_note}`;
    }
  } else if (lower.includes("wrong") || lower.includes("risk")) {
    reply = `What could prove this plan wrong: ${existing.plan.risks_to_plan.join(" | ")}`;
  } else {
    const newBudget = parseInrAmountOffline(message);
    if (newBudget !== null) {
      nextRecord = offlineUpdatePlan(existing.plan_id, {
        budget_inr: newBudget,
        instruction: message,
      });
      diff = nextRecord.diff;
      mutated = true;
      reply = `Updated offline fallback plan: budget ${formatINR(diff!.budget_before_inr)} → ${formatINR(diff!.budget_after_inr)}, spend ${formatINR(diff!.allocated_spend_before_inr)} → ${formatINR(diff!.allocated_spend_after_inr)}. Kept: ${diff!.kept_creators?.length ?? 0}, Reduced: ${diff!.reduced_creators?.length ?? 0}, Dropped: ${diff!.dropped_creators.length}.`;
    } else if (matchedCreator && /(lock|add|include)/.test(lower)) {
      nextRecord = offlineUpdatePlan(existing.plan_id, {
        lock_creator_id: matchedCreator.id,
        instruction: message,
      });
      diff = nextRecord.diff;
      mutated = true;
      reply = `Locked ${matchedCreator.name} into the offline plan.`;
    } else if (matchedCreator && /(remove|drop|exclude)/.test(lower)) {
      nextRecord = offlineUpdatePlan(existing.plan_id, {
        remove_creator_id: matchedCreator.id,
        instruction: message,
      });
      diff = nextRecord.diff;
      mutated = true;
      reply = `Removed ${matchedCreator.name} from the offline plan.`;
    } else {
      reply = `Offline fallback plan backs ${existing.plan.selected_creators.length} creators at ${formatINR(existing.plan.allocated_spend_inr)} (${formatCompactViews(existing.plan.total_predicted_likely_views)} likely views). Try "Why not Aarav Gadgets Hindi?" or "Cut the budget to ₹6,00,000".`;
    }
  }

  const baseId = nextRecord.messages.length + 1;
  const updatedRecord: PlanRecord = {
    ...nextRecord,
    messages: [
      ...nextRecord.messages,
      { id: baseId, role: "user", content: message, diff: null, created_at: now },
      { id: baseId + 1, role: "assistant", content: reply, diff, created_at: now },
    ],
  };
  const map = readPlansMap();
  map.set(updatedRecord.plan_id, updatedRecord);
  writePlansMap(map);

  return { reply, mutated, diff, plan_record: updatedRecord };
}

export function offlineApprovePlan(
  planId: string,
  body: { approved_by: string; asci_acknowledged: boolean; note?: string }
): PlanRecord {
  if (!body.asci_acknowledged) {
    throw new Error("ASCI advertising-disclosure acknowledgment is required before approving.");
  }
  const existing = offlineGetPlan(planId);
  const now = new Date().toISOString();
  const approved: PlanRecord = {
    ...existing,
    status: "approved",
    updated_at: now,
    approval: {
      approved_by: body.approved_by,
      approved_at: now,
      asci_acknowledged: true,
      note: body.note ?? "",
    },
    runtime_mode: "offline_fallback",
  };
  const map = readPlansMap();
  map.set(approved.plan_id, approved);
  writePlansMap(map);
  return approved;
}

export function offlineResetDemo(): void {
  writePlansMap(new Map());
}

export function offlineListCreators() {
  return {
    data_label: "Demo data",
    fee_label: "estimate",
    count: snapshot.creators.length,
    creators: snapshot.creators,
  };
}

export function offlineGetCreatorDetail(creatorId: string | number): CreatorDetailResponse {
  const detail = snapshot.creator_details[String(creatorId)];
  if (!detail) {
    throw new Error(`Creator ${creatorId} not found in offline demo snapshot.`);
  }
  return detail;
}

export function offlineGetAccuracy(): AccuracyReport {
  return snapshot.accuracy;
}

export function offlineGetYouTubeTerms(): YouTubeTermsReport {
  return snapshot.youtube_terms;
}

export function buildPlanCsvString(record: PlanRecord): string {
  const headers = [
    "plan_id",
    "plan_status",
    "budget_inr",
    "reserve_inr",
    "creator_id",
    "creator_name",
    "handle",
    "allocation_tier",
    "allocated_fee_inr",
    "fee_label",
    "predicted_low_views",
    "predicted_likely_views",
    "predicted_high_views",
    "cpv_likely_inr",
    "data_source",
  ];
  const rows = record.plan.selected_creators.map((c) => [
    record.plan_id,
    record.status,
    record.plan.budget_inr,
    record.plan.reserve_inr,
    c.id,
    `"${c.name.replace(/"/g, '""')}"`,
    c.handle,
    c.allocation_tier ?? "dedicated",
    c.allocated_inr ?? c.estimated_fee_inr,
    c.fee_label,
    c.predicted_low_views,
    c.predicted_likely_views,
    c.predicted_high_views,
    c.cpv_likely_inr,
    `"${c.data_source}"`,
  ]);
  return [headers.join(","), ...rows.map((r) => r.join(","))].join("\n");
}
