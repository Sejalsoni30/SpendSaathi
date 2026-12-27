"use client";

import { AlertCircle, CheckSquare, Square } from "lucide-react";
import { useEffect, useState } from "react";
import type { CreatorCheckpoint } from "@/lib/types";

export function ProveWrongCard({
  planId,
  risksToPlan,
  checkpoints,
}: {
  planId: string;
  risksToPlan: string[];
  checkpoints: CreatorCheckpoint[];
}) {
  const storageKey = `spendsaathi-checks-${planId}`;
  const [checkedIds, setCheckedIds] = useState<number[]>([]);

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(storageKey);
      if (saved) setCheckedIds(JSON.parse(saved) as number[]);
    } catch {
      // Ignore storage failures
    }
  }, [storageKey]);

  function toggleCheck(cid: number) {
    setCheckedIds((prev) => {
      const next = prev.includes(cid) ? prev.filter((id) => id !== cid) : [...prev, cid];
      try {
        window.localStorage.setItem(storageKey, JSON.stringify(next));
      } catch {
        // Ignore storage failures
      }
      return next;
    });
  }

  return (
    <section
      aria-label="What could prove us wrong"
      className="min-w-0 rounded-2xl border border-amber-300/80 bg-amber-50/70 p-4 sm:p-5 dark:border-amber-800/70 dark:bg-amber-950/20"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-bold text-amber-950 dark:text-amber-200">
            What Could Prove Us Wrong (Per-Creator Checkpoints)
          </h2>
          <p className="text-xs text-amber-900/80 dark:text-amber-300/90">
            Verify these concrete signals before locking deposits and within 7 days of publishing.
          </p>
        </div>
        <span className="rounded-full bg-white/90 px-2.5 py-0.5 font-mono text-xs font-semibold text-amber-900 dark:bg-slate-900 dark:text-amber-300">
          {checkedIds.length} / {checkpoints.length} checked
        </span>
      </div>

      <ul className="mt-3 space-y-1.5 text-xs text-amber-950 dark:text-amber-200/90">
        {risksToPlan.map((item) => (
          <li key={item} className="flex items-start gap-2">
            <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
            <span>{item}</span>
          </li>
        ))}
      </ul>

      {checkpoints.length > 0 ? (
        <div className="mt-4 grid grid-cols-1 gap-2.5 md:grid-cols-2">
          {checkpoints.map((cp) => {
            const checked = checkedIds.includes(cp.creator_id);
            return (
              <button
                key={cp.creator_id}
                type="button"
                onClick={() => toggleCheck(cp.creator_id)}
                className={`flex items-start gap-2.5 rounded-xl border p-3 text-left transition ${
                  checked
                    ? "border-emerald-300 bg-emerald-50/80 dark:border-emerald-800/70 dark:bg-emerald-950/30"
                    : "border-amber-200 bg-white/90 hover:border-amber-400 dark:border-amber-900/60 dark:bg-slate-900/80"
                }`}
              >
                {checked ? (
                  <CheckSquare className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
                ) : (
                  <Square className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
                )}
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center justify-between gap-1">
                    <span className="text-xs font-bold text-slate-900 dark:text-white">
                      {cp.creator_name}
                    </span>
                    <span
                      className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                        cp.risk_level === "elevated"
                          ? "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300"
                          : cp.risk_level === "moderate"
                          ? "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                          : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                      }`}
                    >
                      {cp.checkpoint_title}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-700 dark:text-slate-300">
                    <strong>Pre-booking:</strong> {cp.pre_booking_check}
                  </p>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400">
                    <strong>Disprove trigger:</strong> {cp.early_signal_to_watch}
                  </p>
                </div>
              </button>
            );
          })}
        </div>
      ) : null}
    </section>
  );
}
