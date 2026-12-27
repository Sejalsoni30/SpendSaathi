import { formatCompactViews } from "@/lib/format";
import type { VideoRecord } from "@/lib/types";

export function CreatorTrendChart({
  videos,
  predictedLikely,
}: {
  videos: VideoRecord[];
  predictedLikely: number;
}) {
  const ordered = [...videos].sort((a, b) => a.published_at.localeCompare(b.published_at));
  if (ordered.length === 0) {
    return null;
  }

  const width = 760;
  const height = 220;
  const padX = 44;
  const padY = 24;
  const innerW = width - padX * 2;
  const innerH = height - padY * 2;

  const maxViews = Math.max(
    predictedLikely,
    ...ordered.map((v) => v.views),
    10_000
  );

  const points = ordered.map((v, idx) => {
    const x = padX + (ordered.length === 1 ? innerW / 2 : (idx / (ordered.length - 1)) * innerW);
    const y = padY + innerH - (v.views / maxViews) * innerH;
    return { x, y, v };
  });

  const polyline = points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
  const predY = padY + innerH - (predictedLikely / maxViews) * innerH;

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
            Chronological Upload Trajectory
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Amber dots = sponsored videos · Emerald dashed line = LightGBM likely forecast (Demo data)
          </p>
        </div>
        <span className="font-mono text-xs text-slate-500 dark:text-slate-400">
          {ordered.length} uploads
        </span>
      </div>
      <div className="overflow-x-auto">
        <svg viewBox={`0 0 ${width} ${height}`} className="h-52 w-full min-w-[520px]">
          {[0, 0.5, 1].map((frac) => {
            const y = padY + innerH - frac * innerH;
            const val = maxViews * frac;
            return (
              <g key={frac}>
                <line
                  x1={padX}
                  x2={width - padX}
                  y1={y}
                  y2={y}
                  stroke="currentColor"
                  className="text-slate-200 dark:text-slate-800"
                  strokeDasharray="3 3"
                />
                <text
                  x={padX - 6}
                  y={y + 4}
                  textAnchor="end"
                  className="fill-slate-400 text-[10px] font-mono"
                >
                  {formatCompactViews(val)}
                </text>
              </g>
            );
          })}

          <line
            x1={padX}
            x2={width - padX}
            y1={predY}
            y2={predY}
            stroke="#109868"
            strokeWidth="1.5"
            strokeDasharray="6 4"
          />

          <polyline
            fill="none"
            stroke="#64748b"
            strokeWidth="2"
            points={polyline}
          />

          {points.map((pt) => (
            <circle
              key={pt.v.video_id}
              cx={pt.x}
              cy={pt.y}
              r={pt.v.is_sponsored ? 4.5 : 3.2}
              fill={pt.v.is_sponsored ? "#e67e22" : "#0b7b54"}
            >
              <title>
                {`${pt.v.published_at.slice(0, 10)}: ${pt.v.views.toLocaleString("en-IN")} views (${
                  pt.v.is_sponsored ? "Sponsored" : "Organic"
                })`}
              </title>
            </circle>
          ))}
        </svg>
      </div>
    </div>
  );
}
