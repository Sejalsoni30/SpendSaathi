"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Download,
  Lock,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
  Unlock,
  WifiOff,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { HowWeKnowPanel } from "@/components/HowWeKnowPanel";
import { PlanChatAndApprovalPanel } from "@/components/PlanChatPanel";
import { ProveWrongCard } from "@/components/ProveWrongCard";
import { ErrorBanner, LoadingSkeleton } from "@/components/StatusViews";
import { ViewRangeBar } from "@/components/ViewRangeBar";
import { WhatChangedPanel } from "@/components/WhatChangedPanel";
import { downloadPlanCsv, getAccuracyReport, getPlan, updatePlan } from "@/lib/api";
import {
  formatCompactViews,
  formatINR,
  formatIndianCount,
  formatNiche,
  formatPercent,
} from "@/lib/format";
import type { AccuracyReport, PlanRecord } from "@/lib/types";

export default function PlanWorkspacePage() {
  const params = useParams<{ id: string }>();
  const planId = params.id;

  const [record, setRecord] = useState<PlanRecord | null>(null);
  const [accuracy, setAccuracy] = useState<AccuracyReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const [budgetDraft, setBudgetDraft] = useState<string>("");
  const [reservePctDraft, setReservePctDraft] = useState<string>("10");
  const [capPctDraft, setCapPctDraft] = useState<string>("35");
  const [risingPctDraft, setRisingPctDraft] = useState<string>("25");
  const [excludedSearch, setExcludedSearch] = useState("");

  const syncDrafts = useCallback((rec: PlanRecord) => {
    setBudgetDraft(String(rec.plan.budget_inr));
    setReservePctDraft(String(Math.round(rec.parsed_goal.reserve_pct * 100)));
    setCapPctDraft(String(Math.round(rec.parsed_goal.max_creator_share_pct * 100)));
    setRisingPctDraft(String(Math.round(rec.parsed_goal.min_rising_share_pct * 100)));
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [data, accData] = await Promise.all([getPlan(planId), getAccuracyReport()]);
      setRecord(data);
      setAccuracy(accData);
      syncDrafts(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load plan.");
    } finally {
      setLoading(false);
    }
  }, [planId, syncDrafts]);

  useEffect(() => {
    void load();
  }, [load]);

  async function runPlanMutation(body: Parameters<typeof updatePlan>[1]) {
    setUpdating(true);
    setActionError(null);
    try {
      const updated = await updatePlan(planId, body);
      setRecord(updated);
      syncDrafts(updated);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Constraint update failed.");
    } finally {
      setUpdating(false);
    }
  }

  function handleApplyControls(e: React.FormEvent) {
    e.preventDefault();
    const budget = Number(budgetDraft);
    const reserve = Number(reservePctDraft) / 100;
    const cap = Number(capPctDraft) / 100;
    const rising = Number(risingPctDraft) / 100;
    if (!Number.isFinite(budget) || budget < 10_000) {
      setActionError("Budget must be at least ₹10,000.");
      return;
    }
    void runPlanMutation({
      budget_inr: Math.round(budget),
      reserve_pct: Math.min(0.8, Math.max(0, reserve)),
      max_creator_share_pct: Math.min(1, Math.max(0.1, cap)),
      min_rising_share_pct: Math.min(1, Math.max(0, rising)),
      instruction: `Updated constraints (Budget ${formatINR(budget)}, Reserve ${reservePctDraft}%, Cap ${capPctDraft}%, Rising ${risingPctDraft}%)`,
    });
  }

  const maxCreatorHighViews = useMemo(() => {
    if (!record) return 1;
    return Math.max(
      ...record.plan.selected_creators.map((c) => c.predicted_high_views),
      1
    );
  }, [record]);

  const filteredExcluded = useMemo(() => {
    if (!record) return [];
    const q = excludedSearch.trim().toLowerCase();
    if (!q) return record.plan.excluded_creators;
    return record.plan.excluded_creators.filter(
      (c) =>
        c.name.toLowerCase().includes(q) ||
        c.handle.toLowerCase().includes(q) ||
        c.reasons.some((r) => r.toLowerCase().includes(q))
    );
  }, [record, excludedSearch]);

  if (loading) {
    return <LoadingSkeleton label="Loading sponsorship allocation plan..." />;
  }

  if (error || !record) {
    return (
      <div className="space-y-4">
        <Link
          href="/"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Home
        </Link>
        <ErrorBanner message={error ?? "Plan not found."} onRetry={load} />
      </div>
    );
  }

  const { plan, parsed_goal: parsedGoal } = record;
  const removedIds = new Set(parsedGoal.removed_creator_ids ?? []);

  return (
    <div className="space-y-6">
      {record.runtime_mode === "offline_fallback" ? (
        <div className="flex items-center gap-2.5 rounded-2xl border border-sky-300 bg-sky-50 px-4 py-3 text-xs text-sky-950 dark:border-sky-800 dark:bg-sky-950/40 dark:text-sky-200">
          <WifiOff className="h-4 w-4 shrink-0 text-sky-600 dark:text-sky-400" />
          <span>
            <strong>Offline Demo Fallback Active:</strong> Backend or internet is unavailable, so
            SpendSaathi is running deterministically on saved <strong>Demo data</strong> and
            template explanations.
          </span>
        </div>
      ) : null}

      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <Link
              href="/"
              className="inline-flex items-center gap-1 font-medium text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Home
            </Link>
            <span className="text-slate-300 dark:text-slate-700">/</span>
            <span className="font-mono text-slate-500 dark:text-slate-400">{record.plan_id}</span>
            <span
              className={`rounded-full px-2.5 py-0.5 font-semibold uppercase ${
                record.status === "approved"
                  ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                  : "bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300"
              }`}
            >
              {record.status}
            </span>
            <span className="rounded-full border border-slate-200 bg-slate-100 px-2.5 py-0.5 text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
              {plan.data_label} · Fees are {plan.fee_label}s
            </span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Campaign Plan Workspace
          </h1>
          <p className="max-w-3xl text-sm text-slate-600 dark:text-slate-300">
            Goal:{" "}
            <span className="font-medium text-slate-800 dark:text-slate-100">
              {record.goal_text}
            </span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {plan.budget_inr !== 600_000 ? (
            <button
              type="button"
              disabled={updating}
              onClick={() =>
                void runPlanMutation({
                  budget_inr: 600_000,
                  instruction: "Cut the budget to ₹6,00,000",
                })
              }
              className="inline-flex items-center gap-1.5 rounded-xl border border-amber-400/70 bg-amber-50 px-3.5 py-2 text-xs font-semibold text-amber-900 hover:bg-amber-100 disabled:opacity-50 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-200 dark:hover:bg-amber-950/60"
            >
              Cut budget to ₹6,00,000
            </button>
          ) : (
            <button
              type="button"
              disabled={updating}
              onClick={() =>
                void runPlanMutation({
                  budget_inr: 1_000_000,
                  instruction: "Restore budget to ₹10,00,000",
                })
              }
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
            >
              Restore ₹10,00,000
            </button>
          )}
          <button
            type="button"
            onClick={() => void downloadPlanCsv(record)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 dark:bg-white dark:text-slate-900 dark:hover:bg-slate-200"
          >
            <Download className="h-3.5 w-3.5" />
            Export CSV
          </button>
        </div>
      </div>

      {/* Executive KPI Strip */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <div className="min-w-0 rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs font-medium text-slate-500 dark:text-slate-400">Total Budget</div>
          <div className="mt-1 text-xl font-bold font-mono tabular-nums text-slate-900 dark:text-white">
            {formatINR(plan.budget_inr)}
          </div>
          <div className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
            Spend + Reserve: {formatINR(plan.spend_plus_reserve_inr)}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs font-medium text-slate-500 dark:text-slate-400">
            Allocated Spend (Est.)
          </div>
          <div className="mt-1 text-xl font-bold font-mono tabular-nums text-brand-600 dark:text-brand-500">
            {formatINR(plan.allocated_spend_inr)}
          </div>
          <div className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
            {plan.selected_creators.length} creators · Unallocated {formatINR(plan.unallocated_inr)}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs font-medium text-slate-500 dark:text-slate-400">Reserve Buffer</div>
          <div className="mt-1 text-xl font-bold font-mono tabular-nums text-slate-900 dark:text-white">
            {formatINR(plan.reserve_inr)}
          </div>
          <div className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
            Cap/creator: {formatINR(plan.creator_cap_inr)}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs font-medium text-slate-500 dark:text-slate-400">
            Likely Views (Low–High)
          </div>
          <div className="mt-1 text-xl font-bold font-mono tabular-nums text-slate-900 dark:text-white">
            {formatCompactViews(plan.total_predicted_likely_views)}
          </div>
          <div className="mt-1 text-[11px] font-mono tabular-nums text-slate-500 dark:text-slate-400">
            {formatCompactViews(plan.total_predicted_low_views)} –{" "}
            {formatCompactViews(plan.total_predicted_high_views)} · ₹{plan.blended_cpv_inr.toFixed(2)}/view
          </div>
        </div>

        <div className="min-w-0 sm:col-span-2 lg:col-span-1 rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs font-medium text-slate-500 dark:text-slate-400">
            Rising-Creator Share
          </div>
          <div className="mt-1 text-xl font-bold font-mono tabular-nums text-slate-900 dark:text-white">
            {formatPercent(plan.actual_rising_share_pct)}
          </div>
          <div className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
            Floor ≥ {formatPercent(plan.min_rising_share_pct, 0)} ({formatINR(plan.actual_rising_spend_inr)})
          </div>
        </div>
      </div>

      {/* Narrative explanation */}
      <div className="rounded-2xl border border-brand-500/30 bg-brand-50/70 p-4 text-sm text-slate-800 dark:border-brand-500/30 dark:bg-brand-700/15 dark:text-slate-200">
        <div className="flex items-start gap-2.5">
          <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-brand-600 dark:text-brand-500" />
          <p>{record.narrative_explanation}</p>
        </div>
      </div>

      {/* Dedicated "What changed" panel */}
      {record.diff ? <WhatChangedPanel diff={record.diff} /> : null}

      {actionError ? <ErrorBanner message={actionError} /> : null}

      {/* Interactive Constraint Bar */}
      <form
        onSubmit={handleApplyControls}
        className="grid grid-cols-2 gap-3 rounded-2xl border border-slate-200 bg-white p-4 sm:grid-cols-5 sm:items-end dark:border-slate-800 dark:bg-slate-900"
      >
        <div>
          <label htmlFor="budget-input" className="block text-xs font-medium text-slate-500 dark:text-slate-400">
            Budget (INR)
          </label>
          <input
            id="budget-input"
            type="number"
            min={10000}
            step={10000}
            value={budgetDraft}
            onChange={(e) => setBudgetDraft(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-sm font-mono dark:border-slate-700 dark:bg-slate-950"
          />
        </div>
        <div>
          <label htmlFor="reserve-input" className="block text-xs font-medium text-slate-500 dark:text-slate-400">
            Reserve (%)
          </label>
          <input
            id="reserve-input"
            type="number"
            min={0}
            max={50}
            value={reservePctDraft}
            onChange={(e) => setReservePctDraft(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-sm font-mono dark:border-slate-700 dark:bg-slate-950"
          />
        </div>
        <div>
          <label htmlFor="cap-input" className="block text-xs font-medium text-slate-500 dark:text-slate-400">
            Creator Cap (%)
          </label>
          <input
            id="cap-input"
            type="number"
            min={15}
            max={100}
            value={capPctDraft}
            onChange={(e) => setCapPctDraft(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-sm font-mono dark:border-slate-700 dark:bg-slate-950"
          />
        </div>
        <div>
          <label htmlFor="rising-input" className="block text-xs font-medium text-slate-500 dark:text-slate-400">
            Min Rising Share (%)
          </label>
          <input
            id="rising-input"
            type="number"
            min={0}
            max={80}
            value={risingPctDraft}
            onChange={(e) => setRisingPctDraft(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-sm font-mono dark:border-slate-700 dark:bg-slate-950"
          />
        </div>
        <button
          type="submit"
          disabled={updating}
          className="col-span-2 sm:col-span-1 inline-flex items-center justify-center gap-1.5 rounded-xl bg-brand-600 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${updating ? "animate-spin" : ""}`} />
          Re-optimise
        </button>
      </form>

      {/* Conversational Q&A, Before/After Diffs, ASCI Reminder & Approval */}
      <PlanChatAndApprovalPanel
        record={record}
        onPlanUpdated={(nextRecord) => {
          setRecord(nextRecord);
          syncDrafts(nextRecord);
        }}
      />

      {/* Backed Creators */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">
            Whom to Back ({plan.selected_creators.length} Creators)
          </h2>
          <span className="text-xs text-slate-500 dark:text-slate-400">
            Click a creator for full historical video diagnostics
          </span>
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {plan.selected_creators.map((c) => (
            <div
              key={c.id}
              className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
            >
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        href={`/creators/${c.id}`}
                        className="text-base font-bold text-slate-900 hover:text-brand-600 dark:text-white dark:hover:text-brand-400"
                      >
                        {c.name}
                      </Link>
                      {c.is_rising ? (
                        <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                          Rising Creator
                        </span>
                      ) : null}
                      {c.allocation_tier === "integration_reduced" ? (
                        <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-semibold text-amber-800 dark:bg-amber-950 dark:text-amber-300">
                          60s Integration (Reduced)
                        </span>
                      ) : null}
                      {c.is_locked ? (
                        <span className="rounded-full bg-sky-100 px-2 py-0.5 text-[11px] font-semibold text-sky-800 dark:bg-sky-950 dark:text-sky-300">
                          Locked
                        </span>
                      ) : null}
                    </div>
                    <div className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                      {c.handle} · {formatNiche(c.niche)} · {c.language} ·{" "}
                      {formatIndianCount(c.subscribers)} subs
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-base font-bold font-mono tabular-nums text-slate-900 dark:text-white">
                      {formatINR(c.allocated_inr ?? c.estimated_fee_inr)}
                    </div>
                    <div className="text-[11px] text-amber-700 dark:text-amber-400">
                      {c.allocation_label ?? "Dedicated video"} · {c.fee_label}
                    </div>
                  </div>
                </div>

                <div className="mt-4">
                  <ViewRangeBar
                    low={c.predicted_low_views}
                    likely={c.predicted_likely_views}
                    high={c.predicted_high_views}
                    maxScale={maxCreatorHighViews}
                  />
                </div>

                <div className="mt-3 flex flex-wrap gap-4 text-xs font-mono tabular-nums text-slate-600 dark:text-slate-300">
                  <span>CPV: ₹{c.cpv_likely_inr.toFixed(2)}</span>
                  <span>Est. Eng: {formatPercent(c.predicted_engagement_rate)}</span>
                  <span>10-video median: {formatCompactViews(c.baseline_median_10_views)}</span>
                </div>

                <ul className="mt-3 space-y-1 text-xs text-slate-600 dark:text-slate-300">
                  {(c.goal_fit_reasons ?? []).slice(0, 1).map((r) => (
                    <li key={r} className="flex items-start gap-1.5">
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-brand-600" />
                      <span>{r}</span>
                    </li>
                  ))}
                  {c.why_factors.slice(0, 2).map((w) => (
                    <li key={w} className="flex items-start gap-1.5">
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-brand-600" />
                      <span>{w}</span>
                    </li>
                  ))}
                  {c.risk_flags.slice(0, 1).map((rf) => (
                    <li key={rf} className="flex items-start gap-1.5 text-amber-700 dark:text-amber-300">
                      <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                      <span>{rf}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 dark:border-slate-800">
                <Link
                  href={`/creators/${c.id}`}
                  className="text-xs font-semibold text-brand-600 hover:underline dark:text-brand-400"
                >
                  Inspect history →
                </Link>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={updating}
                    onClick={() =>
                      void runPlanMutation(
                        c.is_locked
                          ? { unlock_creator_id: c.id, instruction: `Unlocked ${c.name}` }
                          : { lock_creator_id: c.id, instruction: `Locked ${c.name}` }
                      )
                    }
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                  >
                    {c.is_locked ? (
                      <>
                        <Unlock className="h-3 w-3" /> Unlock
                      </>
                    ) : (
                      <>
                        <Lock className="h-3 w-3" /> Lock
                      </>
                    )}
                  </button>
                  <button
                    type="button"
                    disabled={updating}
                    onClick={() =>
                      void runPlanMutation({
                        remove_creator_id: c.id,
                        instruction: `Removed ${c.name}`,
                      })
                    }
                    className="inline-flex items-center gap-1 rounded-lg border border-rose-200 px-2.5 py-1 text-xs font-medium text-rose-700 hover:bg-rose-50 disabled:opacity-50 dark:border-rose-800/70 dark:text-rose-300 dark:hover:bg-rose-950/40"
                  >
                    <Trash2 className="h-3 w-3" /> Remove
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* "How we know" panel */}
      <HowWeKnowPanel accuracy={accuracy} plan={plan} />

      {/* "What could prove us wrong" card with per-creator checkpoints */}
      <ProveWrongCard
        planId={record.plan_id}
        risksToPlan={plan.risks_to_plan}
        checkpoints={plan.creator_checkpoints ?? []}
      />

      {/* What was given up */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-base font-bold text-slate-900 dark:text-white">
          What Was Given Up (Trade-offs)
        </h2>
        <ul className="mt-3 space-y-2 text-sm text-slate-600 dark:text-slate-300">
          {plan.tradeoffs.map((item) => (
            <li key={item} className="flex items-start gap-2">
              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-slate-400" />
              <span>{item}</span>
            </li>
          ))}
        </ul>
      </section>

      {/* Why not this creator? */}
      <section className="min-w-0 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">
              Why Not These Creators? ({plan.excluded_creators.length})
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Every unselected creator includes exact budget cap, CPV, risk, or trade-off reasoning.
            </p>
          </div>
          <div className="relative w-full sm:w-64">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="search"
              value={excludedSearch}
              onChange={(e) => setExcludedSearch(e.target.value)}
              placeholder="Search creator or reason..."
              className="w-full rounded-xl border border-slate-300 bg-slate-50 py-1.5 pl-9 pr-3 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
          </div>
        </div>

        {/* Mobile & Tablet cards */}
        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:hidden">
          {filteredExcluded.map((c) => {
            const isRemoved = removedIds.has(c.creator_id);
            return (
              <div
                key={`mob-${c.creator_id}`}
                className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 text-xs dark:border-slate-800 dark:bg-slate-950/60"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <Link
                      href={`/creators/${c.creator_id}`}
                      className="text-sm font-bold text-slate-900 hover:text-brand-600 dark:text-white"
                    >
                      {c.name}
                    </Link>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400">
                      {formatIndianCount(c.subscribers)} subs · {formatCompactViews(c.predicted_likely_views)} likely · ₹{c.cpv_likely_inr.toFixed(2)} CPV
                    </div>
                  </div>
                  <div className="font-mono font-bold text-slate-900 dark:text-white">
                    {formatINR(c.estimated_fee_inr)}
                  </div>
                </div>
                <p className="mt-2 font-medium text-slate-800 dark:text-slate-200">
                  {c.reasons.join(" ")}
                </p>
                <p className="mt-1 text-slate-500 dark:text-slate-400">{c.swap_tradeoff_note}</p>
                <div className="mt-2.5 flex justify-end">
                  {isRemoved ? (
                    <button
                      type="button"
                      disabled={updating}
                      onClick={() =>
                        void runPlanMutation({
                          restore_creator_id: c.creator_id,
                          instruction: `Restored ${c.name}`,
                        })
                      }
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium dark:border-slate-700 dark:bg-slate-900"
                    >
                      Restore
                    </button>
                  ) : (
                    <button
                      type="button"
                      disabled={updating}
                      onClick={() =>
                        void runPlanMutation({
                          lock_creator_id: c.creator_id,
                          instruction: `Locked ${c.name} into plan`,
                        })
                      }
                      className="inline-flex items-center gap-1 rounded-lg border border-brand-500/50 bg-white px-3 py-1.5 text-xs font-medium text-brand-700 dark:bg-slate-900 dark:text-brand-300"
                    >
                      <Plus className="h-3 w-3" /> Force Lock
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        <div className="mt-4 hidden lg:block overflow-x-auto">
          <table className="w-full min-w-[700px] text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800 dark:text-slate-400">
                <th className="py-2 pr-3">Creator</th>
                <th className="py-2 pr-3">Fee (Est.)</th>
                <th className="py-2 pr-3">Likely Views</th>
                <th className="py-2 pr-3">CPV</th>
                <th className="py-2 pr-3">Reason &amp; Swap Trade-off</th>
                <th className="py-2 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {filteredExcluded.map((c) => {
                const isRemoved = removedIds.has(c.creator_id);
                return (
                  <tr key={c.creator_id} className="align-top">
                    <td className="py-3 pr-3">
                      <Link
                        href={`/creators/${c.creator_id}`}
                        className="font-semibold text-slate-900 hover:text-brand-600 dark:text-white"
                      >
                        {c.name}
                      </Link>
                      <div className="text-xs text-slate-500 dark:text-slate-400">
                        {formatIndianCount(c.subscribers)} subs
                        {c.is_rising ? " · Rising" : ""}
                      </div>
                    </td>
                    <td className="py-3 pr-3 font-mono tabular-nums text-slate-800 dark:text-slate-200">
                      {formatINR(c.estimated_fee_inr)}
                    </td>
                    <td className="py-3 pr-3 font-mono tabular-nums text-slate-700 dark:text-slate-300">
                      {formatCompactViews(c.predicted_likely_views)}
                    </td>
                    <td className="py-3 pr-3 font-mono tabular-nums text-slate-700 dark:text-slate-300">
                      ₹{c.cpv_likely_inr.toFixed(2)}
                    </td>
                    <td className="py-3 pr-3 text-xs text-slate-600 dark:text-slate-300">
                      <div className="font-medium text-slate-800 dark:text-slate-200">
                        {c.reasons.join(" ")}
                      </div>
                      <div className="mt-1 text-slate-500 dark:text-slate-400">
                        {c.swap_tradeoff_note}
                      </div>
                    </td>
                    <td className="py-3 text-right">
                      {isRemoved ? (
                        <button
                          type="button"
                          disabled={updating}
                          onClick={() =>
                            void runPlanMutation({
                              restore_creator_id: c.creator_id,
                              instruction: `Restored ${c.name}`,
                            })
                          }
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                        >
                          Restore
                        </button>
                      ) : (
                        <button
                          type="button"
                          disabled={updating}
                          onClick={() =>
                            void runPlanMutation({
                              lock_creator_id: c.creator_id,
                              instruction: `Locked ${c.name} into plan`,
                            })
                          }
                          className="inline-flex items-center gap-1 rounded-lg border border-brand-500/50 px-2.5 py-1 text-xs font-medium text-brand-700 hover:bg-brand-50 dark:text-brand-300 dark:hover:bg-brand-700/20"
                        >
                          <Plus className="h-3 w-3" /> Force Lock
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
