"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { AlertTriangle, ArrowLeft, CheckCircle2, MapPin, Users } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { CreatorTrendChart } from "@/components/CreatorTrendChart";
import { ErrorBanner, LoadingSkeleton } from "@/components/StatusViews";
import { ViewRangeBar } from "@/components/ViewRangeBar";
import { getCreatorDetail } from "@/lib/api";
import {
  formatCompactViews,
  formatINR,
  formatIndianCount,
  formatNiche,
  formatPercent,
} from "@/lib/format";
import type { CreatorDetailResponse } from "@/lib/types";

export default function CreatorDetailPage() {
  const params = useParams<{ id: string }>();
  const creatorId = params.id;

  const [detail, setDetail] = useState<CreatorDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getCreatorDetail(creatorId);
      setDetail(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load creator.");
    } finally {
      setLoading(false);
    }
  }, [creatorId]);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading) {
    return <LoadingSkeleton label="Loading creator telemetry and LightGBM forecast..." />;
  }

  if (error || !detail) {
    return (
      <div className="space-y-4">
        <Link
          href="/compare"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900 dark:text-slate-400"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Compare
        </Link>
        <ErrorBanner message={error ?? "Creator not found."} onRetry={load} />
      </div>
    );
  }

  const { creator, videos } = detail;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
            <Link href="/compare" className="inline-flex items-center gap-1 hover:text-slate-900 dark:hover:text-white">
              <ArrowLeft className="h-3.5 w-3.5" />
              Compare Creators
            </Link>
            <span>/</span>
            <span className="rounded-full border border-amber-300 bg-amber-50 px-2 py-0.5 font-medium text-amber-800 dark:border-amber-700/60 dark:bg-amber-950/50 dark:text-amber-300">
              {detail.data_label}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">{creator.name}</h1>
            {creator.is_rising ? (
              <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                Rising Creator
              </span>
            ) : null}
          </div>
          <div className="flex flex-wrap items-center gap-4 text-sm text-slate-600 dark:text-slate-300">
            <span>{creator.handle}</span>
            <span>{formatNiche(creator.niche)}</span>
            <span>{creator.language}</span>
            <span className="inline-flex items-center gap-1">
              <MapPin className="h-3.5 w-3.5" />
              {creator.city_region}
            </span>
            <span className="inline-flex items-center gap-1 font-mono">
              <Users className="h-3.5 w-3.5" />
              {formatIndianCount(creator.subscribers)} subscribers
            </span>
          </div>
        </div>

        <div className="w-full sm:w-auto rounded-2xl border border-slate-200 bg-white px-5 py-3 text-left sm:text-right dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500 dark:text-slate-400">
            Estimated Sponsorship Fee ({detail.fee_label})
          </div>
          <div className="text-2xl font-bold font-mono tabular-nums text-slate-900 dark:text-white">
            {formatINR(creator.estimated_fee_inr)}
          </div>
        </div>
      </div>

      {/* Model forecast & diagnostics */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="min-w-0 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 lg:col-span-2 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-bold text-slate-900 dark:text-white">
            Sponsored Video View Forecast (Next Upload)
          </h2>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            LightGBM quantile bands (P10 / P50 / P90) trained only on past uploads vs. trailing 10-video median.
          </p>

          <div className="mt-4">
            <ViewRangeBar
              low={creator.predicted_low_views}
              likely={creator.predicted_likely_views}
              high={creator.predicted_high_views}
            />
          </div>

          <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-xl bg-slate-50 p-3 dark:bg-slate-950">
              <div className="text-[11px] text-slate-500 dark:text-slate-400">10-Video Median</div>
              <div className="mt-1 font-mono text-base font-bold text-slate-900 dark:text-white">
                {formatCompactViews(creator.baseline_median_10_views)}
              </div>
            </div>
            <div className="rounded-xl bg-slate-50 p-3 dark:bg-slate-950">
              <div className="text-[11px] text-slate-500 dark:text-slate-400">Likely CPV</div>
              <div className="mt-1 font-mono text-base font-bold text-brand-600 dark:text-brand-500">
                ₹{creator.cpv_likely_inr.toFixed(2)}
              </div>
            </div>
            <div className="rounded-xl bg-slate-50 p-3 dark:bg-slate-950">
              <div className="text-[11px] text-slate-500 dark:text-slate-400">Est. Engagement</div>
              <div className="mt-1 font-mono text-base font-bold text-slate-900 dark:text-white">
                {formatPercent(creator.predicted_engagement_rate)}
              </div>
            </div>
            <div className="rounded-xl bg-slate-50 p-3 dark:bg-slate-950">
              <div className="text-[11px] text-slate-500 dark:text-slate-400">Sponsor Share</div>
              <div className="mt-1 font-mono text-base font-bold text-slate-900 dark:text-white">
                {formatPercent(creator.sponsor_saturation_ratio, 0)}
              </div>
            </div>
          </div>

          <ul className="mt-4 space-y-1.5 text-sm text-slate-700 dark:text-slate-300">
            {creator.why_factors.map((f) => (
              <li key={f} className="flex items-start gap-2">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" />
                <span>{f}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="min-w-0 rounded-2xl border border-amber-300/70 bg-amber-50/70 p-4 sm:p-5 dark:border-amber-800/60 dark:bg-amber-950/25">
          <h2 className="flex items-center gap-2 text-base font-bold text-amber-950 dark:text-amber-200">
            <AlertTriangle className="h-4 w-4" />
            Risk & Caution Notes
          </h2>
          <div className="mt-2 font-mono text-xs text-amber-900 dark:text-amber-300">
            Composite Risk Score: {(creator.risk_score * 100).toFixed(0)} / 100
          </div>
          <p className="mt-2 text-sm text-amber-900 dark:text-amber-200/90">
            {creator.volatility_note}
          </p>
          {creator.risk_flags.length > 0 ? (
            <ul className="mt-3 space-y-2 text-xs text-amber-950 dark:text-amber-200">
              {creator.risk_flags.map((flag) => (
                <li key={flag} className="rounded-lg bg-white/70 p-2.5 dark:bg-slate-900/60">
                  {flag}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 text-xs text-emerald-800 dark:text-emerald-300">
              No elevated engagement-spike or saturation anomalies detected in recent uploads.
            </p>
          )}
        </div>
      </div>

      <CreatorTrendChart videos={videos} predictedLikely={creator.predicted_likely_views} />

      {/* Video History Table / Mobile Cards */}
      <div className="min-w-0 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-base font-bold text-slate-900 dark:text-white">
          Historical Uploads ({videos.length} videos · {detail.data_label})
        </h2>
        <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:hidden">
          {videos.map((v) => {
            const eng = (v.likes + v.comments) / Math.max(1, v.views);
            return (
              <div
                key={`mob-${v.video_id}`}
                className="rounded-xl border border-slate-200 bg-slate-50/60 p-3 text-xs dark:border-slate-800 dark:bg-slate-950/60"
              >
                <div className="flex items-center justify-between gap-2 text-[11px] text-slate-500 dark:text-slate-400">
                  <span className="font-mono">{v.published_at.slice(0, 10)}</span>
                  <span
                    className={`rounded-full px-2 py-0.5 font-medium ${
                      v.is_sponsored
                        ? "bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300"
                        : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                    }`}
                  >
                    {v.is_sponsored ? "Sponsored" : "Organic"}
                  </span>
                </div>
                <div className="mt-1 font-medium text-slate-900 dark:text-slate-100">{v.title}</div>
                <div className="mt-1.5 flex flex-wrap gap-3 font-mono text-[11px] text-slate-600 dark:text-slate-300">
                  <span>{formatIndianCount(v.views)} views</span>
                  <span>{formatIndianCount(v.likes)} likes</span>
                  <span>{formatPercent(eng, 2)} eng</span>
                </div>
              </div>
            );
          })}
        </div>
        <div className="mt-3 hidden lg:block overflow-x-auto">
          <table className="w-full min-w-[680px] text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800 dark:text-slate-400">
                <th className="py-2 pr-3">Published</th>
                <th className="py-2 pr-3">Video Title</th>
                <th className="py-2 pr-3">Format</th>
                <th className="py-2 pr-3 text-right">Views</th>
                <th className="py-2 pr-3 text-right">Likes</th>
                <th className="py-2 pr-3 text-right">Comments</th>
                <th className="py-2 text-right">Eng. Rate</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {videos.map((v) => {
                const eng = (v.likes + v.comments) / Math.max(1, v.views);
                return (
                  <tr key={v.video_id}>
                    <td className="py-2.5 pr-3 font-mono text-xs text-slate-500 dark:text-slate-400">
                      {v.published_at.slice(0, 10)}
                    </td>
                    <td className="py-2.5 pr-3 font-medium text-slate-800 dark:text-slate-200">
                      {v.title}
                    </td>
                    <td className="py-2.5 pr-3 text-xs">
                      <span
                        className={`rounded-full px-2 py-0.5 font-medium ${
                          v.is_sponsored
                            ? "bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300"
                            : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                        }`}
                      >
                        {v.is_sponsored ? "Sponsored" : "Organic"}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3 text-right font-mono tabular-nums">
                      {formatIndianCount(v.views)}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-mono tabular-nums text-slate-600 dark:text-slate-300">
                      {formatIndianCount(v.likes)}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-mono tabular-nums text-slate-600 dark:text-slate-300">
                      {formatIndianCount(v.comments)}
                    </td>
                    <td className="py-2.5 text-right font-mono tabular-nums">
                      {formatPercent(eng, 2)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
