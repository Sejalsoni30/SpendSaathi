"use client";

import { AlertTriangle, CheckCircle2, Database, Loader2, ShieldAlert } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { ErrorBanner, LoadingSkeleton } from "@/components/StatusViews";
import {
  type FirebaseStatusReport,
  getAccuracyReport,
  getFirebaseStatus,
  getYouTubeTermsReport,
  seedFirebaseDemo,
} from "@/lib/api";
import { formatIndianCount, formatPercent } from "@/lib/format";
import type { AccuracyReport, YouTubeTermsReport } from "@/lib/types";

export default function AccuracyPage() {
  const [accuracy, setAccuracy] = useState<AccuracyReport | null>(null);
  const [terms, setTerms] = useState<YouTubeTermsReport | null>(null);
  const [firebaseStatus, setFirebaseStatus] = useState<FirebaseStatusReport | null>(null);
  const [seedingFb, setSeedingFb] = useState(false);
  const [seedFeedback, setSeedFeedback] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [accRes, termsRes] = await Promise.all([
        getAccuracyReport(),
        getYouTubeTermsReport(),
      ]);
      setAccuracy(accRes);
      setTerms(termsRes);
      void getFirebaseStatus().then(setFirebaseStatus);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load accuracy metrics.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading) {
    return <LoadingSkeleton label="Loading chronological backtest metrics..." />;
  }

  if (error || !accuracy) {
    return <ErrorBanner message={error ?? "No accuracy metrics available."} onRetry={load} />;
  }

  const maxImp = Math.max(...accuracy.feature_importances.map((f) => f.importance), 0.01);

  return (
    <div className="space-y-8">
      <div>
        <div className="inline-flex max-w-full flex-wrap items-center gap-2 rounded-2xl sm:rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-medium text-slate-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300">
          {accuracy.data_label} · Chronological cutoff {accuracy.cutoff_date.slice(0, 10)}
        </div>
        <h1 className="mt-2 text-xl sm:text-2xl font-bold text-slate-900 dark:text-white">
          Model Accuracy & YouTube API Terms Audit
        </h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
          All evaluation metrics come from held-out future videos ({accuracy.test_rows} test rows after{" "}
          {accuracy.train_rows} training rows) using strictly past-only features.
        </p>
      </div>

      {/* Benchmark KPIs */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500 dark:text-slate-400">LightGBM Likely MAE</div>
          <div className="mt-1 font-mono text-2xl font-bold text-brand-600 dark:text-brand-500">
            {formatIndianCount(accuracy.lightgbm.mae_views)} views
          </div>
          <div className="mt-1 text-xs text-emerald-700 dark:text-emerald-300">
            {accuracy.mae_improvement_vs_baseline_pct >= 0 ? "+" : ""}
            {accuracy.mae_improvement_vs_baseline_pct}% better than 10-video median
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500 dark:text-slate-400">
            Median of Last 10 Videos MAE
          </div>
          <div className="mt-1 font-mono text-2xl font-bold text-slate-900 dark:text-white">
            {formatIndianCount(accuracy.baseline_median_10.mae_views)} views
          </div>
          <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Baseline MAPE: {formatPercent(accuracy.baseline_median_10.mape)}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500 dark:text-slate-400">LightGBM MAPE / RMSE</div>
          <div className="mt-1 font-mono text-2xl font-bold text-slate-900 dark:text-white">
            {formatPercent(accuracy.lightgbm.mape)}
          </div>
          <div className="mt-1 text-xs font-mono text-slate-500 dark:text-slate-400">
            RMSE: {formatIndianCount(accuracy.lightgbm.rmse_views)} views
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500 dark:text-slate-400">
            Empirical P10–P90 Coverage
          </div>
          <div className="mt-1 font-mono text-2xl font-bold text-slate-900 dark:text-white">
            {formatPercent(accuracy.interval_coverage)}
          </div>
          <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Actual test videos falling inside [Low, High]
          </div>
        </div>
      </div>

      {/* Feature Importances & Per-Creator Breakdown */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="min-w-0 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-bold text-slate-900 dark:text-white">
            Top Past-Only Model Drivers
          </h2>
          <div className="mt-4 space-y-3">
            {accuracy.feature_importances.map((item) => (
              <div key={item.feature} className="space-y-1">
                <div className="flex justify-between text-xs font-mono">
                  <span className="text-slate-700 dark:text-slate-300">{item.feature}</span>
                  <span className="text-slate-500 dark:text-slate-400">
                    {(item.importance * 100).toFixed(1)}%
                  </span>
                </div>
                <div className="h-2 w-full rounded-full bg-slate-100 dark:bg-slate-800">
                  <div
                    className="h-2 rounded-full bg-brand-600 dark:bg-brand-500"
                    style={{ width: `${(item.importance / maxImp) * 100}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="min-w-0 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-bold text-slate-900 dark:text-white">
            Held-Out Error by Creator
          </h2>
          <div className="mt-3 max-h-80 space-y-2 overflow-y-auto md:hidden">
            {accuracy.per_creator_test_metrics.map((row) => (
              <div
                key={`mob-${row.creator_id}`}
                className="rounded-xl border border-slate-200 bg-slate-50/70 p-2.5 text-xs dark:border-slate-800 dark:bg-slate-950/60"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-slate-900 dark:text-white">
                    {row.creator_name}
                  </span>
                  <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                    {row.test_videos} videos · {formatPercent(row.interval_coverage, 0)} cov
                  </span>
                </div>
                <div className="mt-1 flex justify-between font-mono text-[11px] text-slate-600 dark:text-slate-300">
                  <span>LGBM MAE: {formatIndianCount(row.lgbm_mae_views)}</span>
                  <span className="text-slate-500">
                    Med-10: {formatIndianCount(row.baseline_mae_views)}
                  </span>
                </div>
              </div>
            ))}
          </div>
          <div className="mt-3 hidden max-h-80 overflow-auto md:block">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 uppercase text-slate-500 dark:border-slate-800 dark:text-slate-400">
                  <th className="py-2 pr-2">Creator</th>
                  <th className="py-2 pr-2 text-right">Videos</th>
                  <th className="py-2 pr-2 text-right">LGBM MAE</th>
                  <th className="py-2 pr-2 text-right">Med-10 MAE</th>
                  <th className="py-2 text-right">Coverage</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {accuracy.per_creator_test_metrics.map((row) => (
                  <tr key={row.creator_id}>
                    <td className="py-2 pr-2 font-medium text-slate-800 dark:text-slate-200">
                      {row.creator_name}
                    </td>
                    <td className="py-2 pr-2 text-right font-mono">{row.test_videos}</td>
                    <td className="py-2 pr-2 text-right font-mono">
                      {formatIndianCount(row.lgbm_mae_views)}
                    </td>
                    <td className="py-2 pr-2 text-right font-mono text-slate-500 dark:text-slate-400">
                      {formatIndianCount(row.baseline_mae_views)}
                    </td>
                    <td className="py-2 text-right font-mono">
                      {formatPercent(row.interval_coverage, 0)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Firebase Firestore Status */}
      {firebaseStatus ? (
        <section className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900 dark:text-white">
              <Database className="h-4 w-4 text-brand-600 dark:text-brand-500" />
              Firebase Cloud Firestore Sync ({firebaseStatus.project_id ?? "not configured"})
            </h2>
            <span className="rounded-full border border-slate-200 bg-slate-100 px-2.5 py-0.5 font-mono text-xs font-semibold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200">
              {firebaseStatus.status}
            </span>
          </div>
          <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-300">
            {firebaseStatus.message}
          </p>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            {firebaseStatus.setup_url ? (
              <a
                href={firebaseStatus.setup_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center rounded-xl border border-brand-600/40 bg-brand-50 px-3.5 py-1.5 text-xs font-semibold text-brand-700 hover:bg-brand-100 dark:bg-brand-700/20 dark:text-brand-200"
              >
                Open Firebase Firestore Setup →
              </a>
            ) : null}
            {firebaseStatus.provisioned ? (
              <button
                type="button"
                disabled={seedingFb}
                onClick={async () => {
                  setSeedingFb(true);
                  setSeedFeedback(null);
                  try {
                    const res = await seedFirebaseDemo();
                    setSeedFeedback(
                      res.seeded
                        ? `Synced ${res.creators_synced} creators & model run to Firestore.`
                        : res.message
                    );
                    await load();
                  } finally {
                    setSeedingFb(false);
                  }
                }}
                className="inline-flex items-center gap-1.5 rounded-xl bg-brand-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
              >
                {seedingFb ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
                Sync Demo Creators &amp; Model to Firestore
              </button>
            ) : null}
            {seedFeedback ? (
              <span className="text-xs font-medium text-emerald-700 dark:text-emerald-300">
                {seedFeedback}
              </span>
            ) : null}
          </div>
        </section>
      ) : null}

      {/* YouTube API Terms Compliance Report */}
      {terms ? (
        <section className="rounded-2xl border border-amber-300/80 bg-amber-50/70 p-5 dark:border-amber-800/70 dark:bg-amber-950/25">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-base font-bold text-amber-950 dark:text-amber-200">
              <ShieldAlert className="h-5 w-5" />
              YouTube API Terms Compliance Gate (Checked Before Using Real Data)
            </h2>
            <span className="inline-flex items-center gap-1 rounded-full bg-white px-2.5 py-0.5 text-xs font-semibold text-amber-900 dark:bg-slate-900 dark:text-amber-300">
              {terms.safe_for_real_data_training ? (
                <>
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" /> Ready
                </>
              ) : (
                <>
                  <AlertTriangle className="h-3.5 w-3.5 text-amber-600" />{" "}
                  {terms.conflicts.length} Conflicts Gated
                </>
              )}
            </span>
          </div>
          <p className="mt-1.5 text-sm text-amber-900 dark:text-amber-200/90">
            {terms.recommendation}
          </p>
          <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3">
            {terms.conflicts.map((conflict) => (
              <div
                key={conflict.code}
                className="rounded-xl border border-amber-200 bg-white/90 p-3.5 text-xs dark:border-amber-800/50 dark:bg-slate-900/80"
              >
                <div className="font-mono font-bold text-amber-800 dark:text-amber-300">
                  {conflict.code}
                </div>
                <div className="mt-1 font-semibold text-slate-900 dark:text-white">
                  {conflict.policy_area}
                </div>
                <p className="mt-1 text-slate-600 dark:text-slate-300">{conflict.summary}</p>
                <p className="mt-1.5 text-slate-500 dark:text-slate-400">
                  <strong>Required:</strong> {conflict.resolution_required}
                </p>
              </div>
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}
