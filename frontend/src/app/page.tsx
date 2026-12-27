"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  BarChart3,
  Clock,
  GitCompare,
  Loader2,
  Play,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { ErrorBanner } from "@/components/StatusViews";
import { createPlan, listPlans, resetDemo } from "@/lib/api";
import { formatINR } from "@/lib/format";
import { EXAMPLE_CAMPAIGN_GOAL } from "@/lib/offlineFallback";
import type { PlanSummaryRow } from "@/lib/types";

const EXAMPLE_GOALS = [
  {
    label: "Flagship 5G smartphone · ₹10,00,000",
    text: EXAMPLE_CAMPAIGN_GOAL,
  },
  {
    label: "Developer AI laptops · ₹6,00,000",
    text: "Reach Indian software engineers and college coders for an AI laptop launch in English and Hinglish with ₹6,00,000.",
  },
  {
    label: "Student audio & wearables · ₹7,50,000",
    text: "Promote affordable ANC earbuds and smartwatches to Indian students in Hindi, Tamil, and Telugu with ₹7,50,000.",
  },
];

export default function HomePage() {
  const router = useRouter();
  const [goalText, setGoalText] = useState(EXAMPLE_GOALS[0].text);
  const [submitting, setSubmitting] = useState(false);
  const [loadingExample, setLoadingExample] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [recentPlans, setRecentPlans] = useState<PlanSummaryRow[]>([]);
  const [loadingRecent, setLoadingRecent] = useState(true);
  const [recentError, setRecentError] = useState<string | null>(null);

  const loadRecent = useCallback(async () => {
    setLoadingRecent(true);
    setRecentError(null);
    try {
      const res = await listPlans();
      setRecentPlans(res.plans);
    } catch (err) {
      setRecentError(
        err instanceof Error ? err.message : "Could not load saved plans."
      );
    } finally {
      setLoadingRecent(false);
    }
  }, []);

  useEffect(() => {
    void loadRecent();
    const onReset = () => void loadRecent();
    window.addEventListener("spendsaathi-demo-reset", onReset);
    return () => window.removeEventListener("spendsaathi-demo-reset", onReset);
  }, [loadRecent]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!goalText.trim() || submitting || loadingExample) return;
    setSubmitting(true);
    setError(null);
    try {
      const created = await createPlan({ goal_text: goalText.trim() });
      router.push(`/plans/${created.plan_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate plan.");
      setSubmitting(false);
    }
  }

  async function handleLoadExampleCampaign() {
    if (submitting || loadingExample) return;
    setGoalText(EXAMPLE_CAMPAIGN_GOAL);
    setLoadingExample(true);
    setError(null);
    try {
      const created = await createPlan({ goal_text: EXAMPLE_CAMPAIGN_GOAL });
      router.push(`/plans/${created.plan_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load example campaign.");
      setLoadingExample(false);
    }
  }

  return (
    <div className="space-y-10">
      <section className="relative min-w-0 overflow-hidden rounded-3xl border border-slate-200 bg-white p-5 shadow-sm sm:p-10 dark:border-slate-800 dark:bg-slate-900">
        <div className="max-w-3xl space-y-3 sm:space-y-4">
          <div className="inline-flex max-w-full flex-wrap items-center gap-1.5 rounded-2xl sm:rounded-full border border-brand-500/30 bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-700 dark:border-brand-500/40 dark:bg-brand-700/20 dark:text-brand-100">
            <Sparkles className="h-3.5 w-3.5 shrink-0" />
            <span>Indian Tech YouTube · LightGBM + PuLP Co-Pilot · Demo data</span>
          </div>
          <h1 className="text-2xl font-extrabold tracking-tight text-slate-900 sm:text-4xl dark:text-white">
            Turn one goal sentence and INR budget into an auditable creator plan.
          </h1>
          <p className="text-sm sm:text-base text-slate-600 dark:text-slate-300">
            No forms or filter spreadsheets. Describe who you want to reach and how much to invest —
            SpendSaathi predicts low, likely, and high views from past video behavior and solves a
            constrained budget mix with reserve protection and rising-creator balance.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="mt-7 space-y-4">
          <label htmlFor="goal-input" className="sr-only">
            Campaign goal and budget
          </label>
          <textarea
            id="goal-input"
            rows={4}
            value={goalText}
            onChange={(e) => setGoalText(e.target.value)}
            placeholder="Example: Promote our flagship 5G smartphone in Hinglish with ₹10,00,000 budget..."
            className="w-full min-h-[116px] sm:min-h-[96px] rounded-2xl border border-slate-300 bg-slate-50 px-4 py-3.5 text-sm sm:text-base text-slate-900 shadow-inner placeholder:text-slate-400 focus:border-brand-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-500/25 dark:border-slate-700 dark:bg-slate-950 dark:text-white dark:focus:bg-slate-950"
          />

          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
              Goal presets:
            </span>
            {EXAMPLE_GOALS.map((ex) => (
              <button
                key={ex.label}
                type="button"
                onClick={() => setGoalText(ex.text)}
                className="rounded-full border border-slate-200 bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700 transition hover:border-brand-500 hover:bg-brand-50 hover:text-brand-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:border-brand-500 dark:hover:bg-brand-700/20"
              >
                {ex.label}
              </button>
            ))}
          </div>

          {error ? <ErrorBanner message={error} /> : null}

          <div className="flex flex-col gap-3 pt-1 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-col sm:flex-row sm:flex-wrap items-stretch sm:items-center gap-3">
              <button
                type="submit"
                disabled={submitting || loadingExample || goalText.trim().length < 3}
                className="inline-flex w-full sm:w-auto items-center justify-center gap-2 rounded-xl bg-brand-600 px-6 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {submitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Building plan...
                  </>
                ) : (
                  <>
                    Build Sponsorship Plan
                    <ArrowRight className="h-4 w-4" />
                  </>
                )}
              </button>
              <button
                type="button"
                disabled={submitting || loadingExample}
                onClick={() => void handleLoadExampleCampaign()}
                className="inline-flex w-full sm:w-auto items-center justify-center gap-2 rounded-xl border border-brand-600/40 bg-brand-50 px-5 py-3 text-sm font-semibold text-brand-700 transition hover:bg-brand-100 disabled:opacity-60 dark:border-brand-500/40 dark:bg-brand-700/20 dark:text-brand-100 dark:hover:bg-brand-700/30"
              >
                {loadingExample ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Loading example...
                  </>
                ) : (
                  <>
                    <Play className="h-4 w-4" />
                    Load example campaign
                  </>
                )}
              </button>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Works offline or without API keys via Demo data &amp; template fallback.
            </p>
          </div>
        </form>
      </section>

      <section className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <TrendingUp className="h-5 w-5 text-brand-600 dark:text-brand-500" />
          <h2 className="mt-3 text-base font-bold text-slate-900 dark:text-white">
            Beyond Follower Counts
          </h2>
          <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-300">
            Spots rising creators with accelerating 3-over-10 video trends and exposes stagnant
            mega-channels or engagement-spike mismatches.
          </p>
        </div>

        <Link
          href="/compare"
          className="group rounded-2xl border border-slate-200 bg-white p-5 transition hover:border-brand-500/60 dark:border-slate-800 dark:bg-slate-900"
        >
          <GitCompare className="h-5 w-5 text-brand-600 dark:text-brand-500" />
          <h2 className="mt-3 flex items-center gap-1.5 text-base font-bold text-slate-900 group-hover:text-brand-600 dark:text-white dark:group-hover:text-brand-400">
            Compare Indian Tech Creators
            <ArrowRight className="h-4 w-4" />
          </h2>
          <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-300">
            Inspect side-by-side fee estimates, expected CPV, and predicted Low / Likely / High
            view bands across all 18 demo channels.
          </p>
        </Link>

        <Link
          href="/accuracy"
          className="group rounded-2xl border border-slate-200 bg-white p-5 transition hover:border-brand-500/60 dark:border-slate-800 dark:bg-slate-900"
        >
          <BarChart3 className="h-5 w-5 text-brand-600 dark:text-brand-500" />
          <h2 className="mt-3 flex items-center gap-1.5 text-base font-bold text-slate-900 group-hover:text-brand-600 dark:text-white dark:group-hover:text-brand-400">
            Model Accuracy &amp; Terms
            <ArrowRight className="h-4 w-4" />
          </h2>
          <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-300">
            Review real chronological time-split metrics against the 10-video median baseline and
            YouTube API Terms safeguards.
          </p>
        </Link>
      </section>

      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900 dark:text-white">
            <Clock className="h-5 w-5 text-slate-400" />
            Recent Plans
          </h2>
          <div className="flex items-center gap-3">
            {recentPlans.length > 0 ? (
              <button
                type="button"
                onClick={async () => {
                  await resetDemo();
                  await loadRecent();
                }}
                className="inline-flex items-center gap-1 text-xs font-semibold text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Clear &amp; Reset Demo
              </button>
            ) : null}
            <span className="inline-flex items-center gap-1 text-xs text-slate-500 dark:text-slate-400">
              <ShieldCheck className="h-4 w-4 text-brand-600" />
              Spend + Reserve ≤ Budget enforced
            </span>
          </div>
        </div>

        {loadingRecent ? (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="h-24 animate-pulse rounded-2xl bg-slate-200/70 dark:bg-slate-800/70" />
            <div className="h-24 animate-pulse rounded-2xl bg-slate-200/70 dark:bg-slate-800/70" />
          </div>
        ) : recentError ? (
          <ErrorBanner message={recentError} onRetry={loadRecent} />
        ) : recentPlans.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white/60 p-6 text-sm text-slate-500 dark:border-slate-700 dark:bg-slate-900/50 dark:text-slate-400">
            No saved plans yet. Click <strong>Load example campaign</strong> or enter your own goal above.
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {recentPlans.map((p) => (
              <Link
                key={p.plan_id}
                href={`/plans/${p.plan_id}`}
                className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-4 transition hover:border-brand-500/60 dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="line-clamp-2 text-sm font-medium text-slate-900 dark:text-slate-100">
                    {p.goal_text}
                  </p>
                  <span
                    className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold uppercase ${
                      p.status === "approved"
                        ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                        : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                    }`}
                  >
                    {p.status}
                  </span>
                </div>
                <div className="mt-3 flex flex-wrap items-center gap-4 text-xs font-mono tabular-nums text-slate-500 dark:text-slate-400">
                  <span>Budget: {formatINR(p.budget_inr)}</span>
                  <span>Spend: {formatINR(p.allocated_spend_inr)}</span>
                  <span>Reserve: {formatINR(p.reserve_inr)}</span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
