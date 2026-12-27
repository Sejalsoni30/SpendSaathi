import { AlertTriangle, RefreshCw, ShieldAlert } from "lucide-react";

export function LoadingSkeleton({ label = "Loading SpendSaathi data..." }: { label?: string }) {
  return (
    <div className="space-y-4" role="status" aria-live="polite">
      <div className="text-sm font-medium text-slate-500 dark:text-slate-400">{label}</div>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="h-24 animate-pulse rounded-2xl bg-slate-200/70 dark:bg-slate-800/70" />
        <div className="h-24 animate-pulse rounded-2xl bg-slate-200/70 dark:bg-slate-800/70" />
        <div className="h-24 animate-pulse rounded-2xl bg-slate-200/70 dark:bg-slate-800/70" />
      </div>
      <div className="h-64 animate-pulse rounded-2xl bg-slate-200/60 dark:bg-slate-800/60" />
    </div>
  );
}

export function ErrorBanner({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="flex flex-col gap-3 rounded-2xl border border-rose-300 bg-rose-50 p-4 text-rose-900 sm:flex-row sm:items-center sm:justify-between dark:border-rose-800/70 dark:bg-rose-950/40 dark:text-rose-200"
    >
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600 dark:text-rose-400" />
        <div className="text-sm leading-relaxed">{message}</div>
      </div>
      {onRetry ? (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-semibold text-rose-800 hover:bg-rose-100 dark:border-rose-700 dark:bg-rose-900/50 dark:text-rose-100"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Retry
        </button>
      ) : null}
    </div>
  );
}

export function DisclaimerFooter() {
  return (
    <footer className="border-t border-slate-200 bg-white/80 py-5 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-950/80 dark:text-slate-400">
      <div className="mx-auto flex max-w-7xl flex-col gap-2 px-4 sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
        <div className="flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
          <span>
            <strong>Demo data</strong> (Indian tech YouTube creators) · All creator fees are{" "}
            <strong>estimates</strong> · All figures come from SQLite, LightGBM, and PuLP.
          </span>
        </div>
        <div>
          No sales, ROI, or certain fraud claims ·{" "}
          <a href="/accuracy" className="underline hover:text-slate-800 dark:hover:text-slate-200">
            Model Accuracy & YouTube API Terms
          </a>
        </div>
      </div>
    </footer>
  );
}
