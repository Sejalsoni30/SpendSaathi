import { formatCompactViews } from "@/lib/format";

export function ViewRangeBar({
  low,
  likely,
  high,
  maxScale,
}: {
  low: number;
  likely: number;
  high: number;
  maxScale?: number;
}) {
  const ceiling = Math.max(high, maxScale ?? high, 1);
  const lowPct = Math.min(100, Math.max(2, (low / ceiling) * 100));
  const likelyPct = Math.min(100, Math.max(lowPct, (likely / ceiling) * 100));
  const highPct = Math.min(100, Math.max(likelyPct, (high / ceiling) * 100));

  return (
    <div className="space-y-1.5">
      <div className="relative h-2.5 w-full rounded-full bg-slate-200 dark:bg-slate-800">
        <div
          className="absolute top-0 h-2.5 rounded-full bg-brand-500/35 dark:bg-brand-500/40"
          style={{ left: `${lowPct}%`, width: `${Math.max(2, highPct - lowPct)}%` }}
        />
        <div
          className="absolute -top-0.5 h-3.5 w-1.5 -translate-x-1/2 rounded-full bg-brand-600 dark:bg-brand-500"
          style={{ left: `${likelyPct}%` }}
          title={`Likely: ${likely.toLocaleString("en-IN")} views`}
        />
      </div>
      <div className="flex items-center justify-between text-[11px] font-mono tabular-nums text-slate-500 dark:text-slate-400">
        <span>Low {formatCompactViews(low)}</span>
        <span className="font-semibold text-slate-800 dark:text-slate-200">
          Likely {formatCompactViews(likely)}
        </span>
        <span>High {formatCompactViews(high)}</span>
      </div>
    </div>
  );
}
