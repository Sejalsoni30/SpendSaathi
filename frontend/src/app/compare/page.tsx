"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ErrorBanner, LoadingSkeleton } from "@/components/StatusViews";
import { ViewRangeBar } from "@/components/ViewRangeBar";
import { listCreators } from "@/lib/api";
import {
  formatCompactViews,
  formatINR,
  formatIndianCount,
  formatNiche,
  formatPercent,
} from "@/lib/format";
import type { CreatorPredictionItem } from "@/lib/types";

export default function ComparePage() {
  const [creators, setCreators] = useState<CreatorPredictionItem[]>([]);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sortBy, setSortBy] = useState<"cpv" | "likely_views" | "subscribers">("cpv");

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listCreators();
      setCreators(res.creators);
      setSelectedIds(res.creators.slice(0, 4).map((c) => c.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch creators.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  function togglePin(id: number) {
    setSelectedIds((prev) => {
      if (prev.includes(id)) {
        return prev.length > 1 ? prev.filter((x) => x !== id) : prev;
      }
      if (prev.length >= 4) {
        return [...prev.slice(1), id];
      }
      return [...prev, id];
    });
  }

  const creatorById = useMemo(
    () => new Map(creators.map((c) => [c.id, c])),
    [creators]
  );

  const pinnedCreators = useMemo(
    () => selectedIds.map((id) => creatorById.get(id)).filter((c): c is CreatorPredictionItem => Boolean(c)),
    [selectedIds, creatorById]
  );

  const sortedCreators = useMemo(() => {
    return [...creators].sort((a, b) => {
      if (sortBy === "cpv") return a.cpv_likely_inr - b.cpv_likely_inr;
      if (sortBy === "likely_views") return b.predicted_likely_views - a.predicted_likely_views;
      return b.subscribers - a.subscribers;
    });
  }, [creators, sortBy]);

  if (loading) {
    return <LoadingSkeleton label="Loading 18 Indian tech YouTube creators..." />;
  }

  if (error) {
    return <ErrorBanner message={error} onRetry={load} />;
  }

  const maxViews = Math.max(...creators.map((c) => c.predicted_high_views), 1);

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Compare Indian Tech YouTube Creators
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-300">
            Pin up to 4 creators side-by-side to see why follower counts alone can mislead versus
            predicted CPV and engagement depth. All figures are Demo data and fee estimates.
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="text-slate-500 dark:text-slate-400">Sort roster:</span>
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as "cpv" | "likely_views" | "subscribers")}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-medium dark:border-slate-700 dark:bg-slate-900"
          >
            <option value="cpv">Best CPV (₹/view)</option>
            <option value="likely_views">Highest Likely Views</option>
            <option value="subscribers">Highest Subscribers</option>
          </select>
        </div>
      </div>

      {/* Side-by-side pinned comparison */}
      <section className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        {pinnedCreators.map((c) => (
          <div
            key={c.id}
            className="flex min-w-0 flex-col justify-between rounded-2xl border border-brand-500/40 bg-white p-4 shadow-sm dark:border-brand-500/30 dark:bg-slate-900"
          >
            <div>
              <div className="flex items-start justify-between gap-2">
                <Link
                  href={`/creators/${c.id}`}
                  className="text-base font-bold text-slate-900 hover:text-brand-600 dark:text-white"
                >
                  {c.name}
                </Link>
                {c.is_rising ? (
                  <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                    Rising
                  </span>
                ) : null}
              </div>
              <div className="text-xs text-slate-500 dark:text-slate-400">
                {formatNiche(c.niche)} · {c.language}
              </div>

              <dl className="mt-4 space-y-2 text-xs">
                <div className="flex justify-between">
                  <dt className="text-slate-500 dark:text-slate-400">Fee (estimate)</dt>
                  <dd className="font-mono font-semibold text-slate-900 dark:text-white">
                    {formatINR(c.estimated_fee_inr)}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-500 dark:text-slate-400">Subscribers</dt>
                  <dd className="font-mono">{formatIndianCount(c.subscribers)}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-500 dark:text-slate-400">Likely CPV</dt>
                  <dd className="font-mono font-semibold text-brand-600 dark:text-brand-500">
                    ₹{c.cpv_likely_inr.toFixed(2)}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-500 dark:text-slate-400">Est. Engagement</dt>
                  <dd className="font-mono">{formatPercent(c.predicted_engagement_rate)}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-500 dark:text-slate-400">Risk Score</dt>
                  <dd className="font-mono">{(c.risk_score * 100).toFixed(0)} / 100</dd>
                </div>
              </dl>

              <div className="mt-4">
                <ViewRangeBar
                  low={c.predicted_low_views}
                  likely={c.predicted_likely_views}
                  high={c.predicted_high_views}
                  maxScale={maxViews}
                />
              </div>
            </div>

            <div className="mt-4 border-t border-slate-100 pt-2.5 text-[11px] text-slate-500 dark:border-slate-800 dark:text-slate-400">
              {c.volatility_note}
            </div>
          </div>
        ))}
      </section>

      {/* Full Roster Table & Mobile Cards */}
      <section className="min-w-0 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-base font-bold text-slate-900 dark:text-white">
          Full Indian Tech YouTube Roster (Demo data)
        </h2>
        <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:hidden">
          {sortedCreators.map((c) => {
            const pinned = selectedIds.includes(c.id);
            return (
              <div
                key={`mob-${c.id}`}
                className="rounded-xl border border-slate-200 bg-slate-50/60 p-3 text-xs dark:border-slate-800 dark:bg-slate-950/60"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <Link
                      href={`/creators/${c.id}`}
                      className="text-sm font-bold text-slate-900 hover:text-brand-600 dark:text-white"
                    >
                      {c.name}
                    </Link>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400">
                      {formatNiche(c.niche)} · {c.language}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => togglePin(c.id)}
                    className={`shrink-0 rounded-md px-2.5 py-1 text-xs font-semibold ${
                      pinned
                        ? "bg-brand-600 text-white"
                        : "border border-slate-300 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                    }`}
                  >
                    {pinned ? "Pinned" : "Pin"}
                  </button>
                </div>
                <div className="mt-2 grid grid-cols-2 gap-1.5 font-mono text-[11px] text-slate-700 dark:text-slate-300">
                  <span>Fee: {formatINR(c.estimated_fee_inr)}</span>
                  <span>Subs: {formatIndianCount(c.subscribers)}</span>
                  <span>Likely: {formatCompactViews(c.predicted_likely_views)}</span>
                  <span className="font-semibold text-brand-600 dark:text-brand-500">
                    CPV: ₹{c.cpv_likely_inr.toFixed(2)}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
        <div className="mt-3 hidden lg:block overflow-x-auto">
          <table className="w-full min-w-[820px] text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800 dark:text-slate-400">
                <th className="py-2 pr-3">Pin</th>
                <th className="py-2 pr-3">Creator</th>
                <th className="py-2 pr-3">Niche & Lang</th>
                <th className="py-2 pr-3 text-right">Subscribers</th>
                <th className="py-2 pr-3 text-right">Fee (Est.)</th>
                <th className="py-2 pr-3 text-right">Likely Views</th>
                <th className="py-2 pr-3 text-right">CPV</th>
                <th className="py-2 text-right">Engagement</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {sortedCreators.map((c) => {
                const pinned = selectedIds.includes(c.id);
                return (
                  <tr key={c.id}>
                    <td className="py-2.5 pr-3">
                      <button
                        type="button"
                        onClick={() => togglePin(c.id)}
                        className={`rounded-md px-2 py-1 text-xs font-semibold ${
                          pinned
                            ? "bg-brand-600 text-white"
                            : "border border-slate-300 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300"
                        }`}
                      >
                        {pinned ? "Pinned" : "Pin"}
                      </button>
                    </td>
                    <td className="py-2.5 pr-3">
                      <Link
                        href={`/creators/${c.id}`}
                        className="font-semibold text-slate-900 hover:text-brand-600 dark:text-white"
                      >
                        {c.name}
                      </Link>
                      {c.is_rising ? (
                        <span className="ml-2 rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                          Rising
                        </span>
                      ) : null}
                    </td>
                    <td className="py-2.5 pr-3 text-xs text-slate-600 dark:text-slate-300">
                      {formatNiche(c.niche)} · {c.language}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-mono tabular-nums">
                      {formatIndianCount(c.subscribers)}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-mono tabular-nums">
                      {formatINR(c.estimated_fee_inr)}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-mono tabular-nums">
                      {formatCompactViews(c.predicted_likely_views)}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-mono tabular-nums font-semibold text-brand-600 dark:text-brand-500">
                      ₹{c.cpv_likely_inr.toFixed(2)}
                    </td>
                    <td className="py-2.5 text-right font-mono tabular-nums">
                      {formatPercent(c.predicted_engagement_rate)}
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
