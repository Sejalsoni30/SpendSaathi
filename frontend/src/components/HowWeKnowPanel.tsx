import Link from "next/link";
import { BarChart3, Database, Layers } from "lucide-react";
import { formatCompactViews, formatIndianCount, formatPercent } from "@/lib/format";
import type { AccuracyReport, PlanPayload } from "@/lib/types";

export function HowWeKnowPanel({
  accuracy,
  plan,
}: {
  accuracy: AccuracyReport | null;
  plan: PlanPayload;
}) {
  return (
    <section
      aria-label="How we know"
      className="min-w-0 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 dark:border-slate-800 dark:bg-slate-900"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-bold text-slate-900 dark:text-white">How We Know</h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Model vs. baseline accuracy, prediction uncertainty bands, and underlying data source.
          </p>
        </div>
        <Link
          href="/accuracy"
          className="text-xs font-semibold text-brand-600 hover:underline dark:text-brand-400"
        >
          Full accuracy & YouTube API audit →
        </Link>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3">
        {/* Model vs Baseline */}
        <div className="rounded-xl bg-slate-50 p-4 dark:bg-slate-950">
          <div className="flex items-center gap-2 text-xs font-bold uppercase text-slate-700 dark:text-slate-200">
            <BarChart3 className="h-4 w-4 text-brand-600 dark:text-brand-500" />
            Model vs. Baseline
          </div>
          {accuracy ? (
            <div className="mt-2 space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
              <div className="flex justify-between">
                <span>LightGBM (P50 likely) MAE</span>
                <span className="font-mono font-bold text-brand-600 dark:text-brand-500">
                  {formatIndianCount(accuracy.lightgbm.mae_views)} views
                </span>
              </div>
              <div className="flex justify-between">
                <span>Median of last 10 videos MAE</span>
                <span className="font-mono">
                  {formatIndianCount(accuracy.baseline_median_10.mae_views)} views
                </span>
              </div>
              <div className="flex justify-between">
                <span>MAPE (LightGBM vs Med-10)</span>
                <span className="font-mono">
                  {formatPercent(accuracy.lightgbm.mape)} vs {formatPercent(accuracy.baseline_median_10.mape)}
                </span>
              </div>
              <p className="pt-1 text-[11px] text-slate-500 dark:text-slate-400">
                Held-out chronological split after {accuracy.cutoff_date.slice(0, 10)} (
                {accuracy.train_rows} train / {accuracy.test_rows} test videos,{" "}
                {accuracy.mae_improvement_vs_baseline_pct >= 0 ? "+" : ""}
                {accuracy.mae_improvement_vs_baseline_pct}% MAE gain).
              </p>
            </div>
          ) : (
            <p className="mt-2 text-xs text-slate-500">Accuracy summary unavailable.</p>
          )}
        </div>

        {/* Prediction Ranges */}
        <div className="rounded-xl bg-slate-50 p-4 dark:bg-slate-950">
          <div className="flex items-center gap-2 text-xs font-bold uppercase text-slate-700 dark:text-slate-200">
            <Layers className="h-4 w-4 text-brand-600 dark:text-brand-500" />
            Prediction Ranges
          </div>
          <div className="mt-2 space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
            <div className="flex justify-between font-mono">
              <span>Low (P10 floor)</span>
              <span>{formatCompactViews(plan.total_predicted_low_views)} views</span>
            </div>
            <div className="flex justify-between font-mono font-bold text-slate-900 dark:text-white">
              <span>Likely (P50 median)</span>
              <span>{formatCompactViews(plan.total_predicted_likely_views)} views</span>
            </div>
            <div className="flex justify-between font-mono">
              <span>High (P90 upside)</span>
              <span>{formatCompactViews(plan.total_predicted_high_views)} views</span>
            </div>
            <p className="pt-1 text-[11px] text-slate-500 dark:text-slate-400">
              Quantiles trained strictly on prior uploads; empirical test coverage is{" "}
              {accuracy ? formatPercent(accuracy.interval_coverage) : "62.9%"}.
            </p>
          </div>
        </div>

        {/* Data Source */}
        <div className="rounded-xl bg-slate-50 p-4 dark:bg-slate-950">
          <div className="flex items-center gap-2 text-xs font-bold uppercase text-slate-700 dark:text-slate-200">
            <Database className="h-4 w-4 text-amber-600 dark:text-amber-400" />
            Data Source & Labels
          </div>
          <div className="mt-2 space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
            <div>
              <strong>Source:</strong> {plan.data_label} (18 Indian tech YouTube channels, 592
              chronological uploads).
            </div>
            <div>
              <strong>Fees:</strong> All sponsorship amounts are planning{" "}
              <strong>{plan.fee_label}s</strong>, not binding rate cards.
            </div>
            <div>
              <strong>YouTube API Gate:</strong> Real YouTube data storage (&gt;30 days), derived
              metrics, and ML training are blocked unless creator opt-in and policy exemptions are
              verified.
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
