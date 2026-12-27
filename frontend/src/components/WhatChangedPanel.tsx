import { ArrowRight, CheckCircle2, MinusCircle, PlusCircle, TrendingDown, TrendingUp } from "lucide-react";
import { formatCompactViews, formatINR } from "@/lib/format";
import type { PlanDiff } from "@/lib/types";

export function WhatChangedPanel({ diff }: { diff: PlanDiff }) {
  const kept = diff.kept_creators ?? [];
  const reduced = diff.reduced_creators ?? [];
  const expanded = diff.expanded_creators ?? [];
  const dropped = diff.dropped_creators ?? [];
  const added = diff.added_creators ?? [];

  return (
    <section
      aria-label="What changed"
      className="min-w-0 rounded-2xl border border-sky-300/80 bg-sky-50/70 p-4 sm:p-5 dark:border-sky-800/70 dark:bg-sky-950/30"
    >
      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
        <div className="min-w-0">
          <h2 className="text-base font-bold break-words text-sky-950 dark:text-sky-100">
            What Changed ({formatINR(diff.budget_before_inr)} → {formatINR(diff.budget_after_inr)})
          </h2>
          <p className="text-xs text-sky-900/80 dark:text-sky-300/90">
            Side-by-side allocation shift showing creators kept, reduced, dropped, and added.
          </p>
        </div>
        <div className="flex flex-wrap gap-x-3 gap-y-1 font-mono text-xs tabular-nums text-sky-950 dark:text-sky-200">
          <span>
            Spend: {formatINR(diff.allocated_spend_before_inr)} →{" "}
            {formatINR(diff.allocated_spend_after_inr)}
          </span>
          <span>
            Reserve: {formatINR(diff.reserve_before_inr)} → {formatINR(diff.reserve_after_inr)}
          </span>
          <span>
            Likely views: {formatCompactViews(diff.likely_views_before)} →{" "}
            {formatCompactViews(diff.likely_views_after)}
          </span>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
        {/* Kept */}
        <div className="rounded-xl border border-emerald-200 bg-white/90 p-3.5 dark:border-emerald-900/60 dark:bg-slate-900/80">
          <div className="flex items-center gap-1.5 text-xs font-bold uppercase text-emerald-700 dark:text-emerald-300">
            <CheckCircle2 className="h-3.5 w-3.5" />
            Kept ({kept.length})
          </div>
          {kept.length === 0 ? (
            <p className="mt-2 text-xs text-slate-400">None unchanged</p>
          ) : (
            <ul className="mt-2 space-y-1.5 text-xs">
              {kept.map((c) => (
                <li key={c.creator_id} className="flex items-center justify-between gap-2">
                  <span className="font-medium text-slate-800 dark:text-slate-200">{c.name}</span>
                  <span className="font-mono tabular-nums text-slate-600 dark:text-slate-400">
                    {formatINR(c.allocated_after_inr)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Reduced */}
        <div className="rounded-xl border border-amber-200 bg-white/90 p-3.5 dark:border-amber-900/60 dark:bg-slate-900/80">
          <div className="flex items-center gap-1.5 text-xs font-bold uppercase text-amber-700 dark:text-amber-300">
            <TrendingDown className="h-3.5 w-3.5" />
            Reduced ({reduced.length})
          </div>
          {reduced.length === 0 ? (
            <p className="mt-2 text-xs text-slate-400">No creators reduced</p>
          ) : (
            <ul className="mt-2 space-y-2 text-xs">
              {reduced.map((c) => (
                <li key={c.creator_id} className="space-y-0.5">
                  <div className="font-semibold text-slate-900 dark:text-white">{c.name}</div>
                  <div className="flex items-center gap-1 font-mono tabular-nums text-amber-800 dark:text-amber-300">
                    <span>{formatINR(c.allocated_before_inr)}</span>
                    <ArrowRight className="h-3 w-3" />
                    <span>{formatINR(c.allocated_after_inr)}</span>
                  </div>
                  <div className="text-[11px] text-slate-500 dark:text-slate-400">
                    {c.tier_before} → {c.tier_after}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Dropped */}
        <div className="rounded-xl border border-rose-200 bg-white/90 p-3.5 dark:border-rose-900/60 dark:bg-slate-900/80">
          <div className="flex items-center gap-1.5 text-xs font-bold uppercase text-rose-700 dark:text-rose-300">
            <MinusCircle className="h-3.5 w-3.5" />
            Dropped ({dropped.length})
          </div>
          {dropped.length === 0 ? (
            <p className="mt-2 text-xs text-slate-400">No creators dropped</p>
          ) : (
            <ul className="mt-2 space-y-1.5 text-xs">
              {dropped.map((c) => (
                <li key={c.creator_id} className="flex items-center justify-between gap-2">
                  <span className="font-medium text-slate-800 dark:text-slate-200">{c.name}</span>
                  <span className="font-mono tabular-nums text-rose-700 dark:text-rose-300">
                    −{formatINR(c.allocated_inr)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Added / Expanded */}
        <div className="rounded-xl border border-sky-200 bg-white/90 p-3.5 dark:border-sky-900/60 dark:bg-slate-900/80">
          <div className="flex items-center gap-1.5 text-xs font-bold uppercase text-sky-700 dark:text-sky-300">
            {expanded.length > 0 ? (
              <TrendingUp className="h-3.5 w-3.5" />
            ) : (
              <PlusCircle className="h-3.5 w-3.5" />
            )}
            Added / Expanded ({added.length + expanded.length})
          </div>
          {added.length === 0 && expanded.length === 0 ? (
            <p className="mt-2 text-xs text-slate-400">No additions or expansions</p>
          ) : (
            <ul className="mt-2 space-y-1.5 text-xs">
              {added.map((c) => (
                <li key={`add-${c.creator_id}`} className="flex items-center justify-between gap-2">
                  <span className="font-medium text-slate-800 dark:text-slate-200">+ {c.name}</span>
                  <span className="font-mono tabular-nums text-sky-700 dark:text-sky-300">
                    {formatINR(c.allocated_inr)}
                  </span>
                </li>
              ))}
              {expanded.map((c) => (
                <li key={`exp-${c.creator_id}`} className="flex items-center justify-between gap-2">
                  <span className="font-medium text-slate-800 dark:text-slate-200">↑ {c.name}</span>
                  <span className="font-mono tabular-nums text-sky-700 dark:text-sky-300">
                    {formatINR(c.allocated_before_inr)} → {formatINR(c.allocated_after_inr)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </section>
  );
}
