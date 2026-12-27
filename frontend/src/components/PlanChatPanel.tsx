"use client";

import { CheckCircle2, Loader2, MessageSquare, Send, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { ErrorBanner } from "@/components/StatusViews";
import { approvePlan, sendPlanChat } from "@/lib/api";
import { formatCompactViews, formatINR } from "@/lib/format";
import type { PlanRecord } from "@/lib/types";

const QUICK_PROMPTS = [
  "Why not Aarav Gadgets Hindi?",
  "Cut the budget to ₹6,00,000",
  "Lock KiranByte Rising",
  "What could prove this plan wrong?",
];

export function PlanChatAndApprovalPanel({
  record,
  onPlanUpdated,
}: {
  record: PlanRecord;
  onPlanUpdated: (nextRecord: PlanRecord) => void;
}) {
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);

  const [approverName, setApproverName] = useState(
    record.approval?.approved_by ?? "Campaign Manager"
  );
  const [approvalNote, setApprovalNote] = useState(record.approval?.note ?? "");
  const [asciAck, setAsciAck] = useState(Boolean(record.approval?.asci_acknowledged));
  const [approving, setApproving] = useState(false);
  const [approvalError, setApprovalError] = useState<string | null>(null);

  async function submitChat(text: string) {
    const trimmed = text.trim();
    if (!trimmed || sending) return;
    setSending(true);
    setChatError(null);
    try {
      const res = await sendPlanChat(record.plan_id, trimmed);
      onPlanUpdated(res.plan_record);
      setMessage("");
    } catch (err) {
      setChatError(err instanceof Error ? err.message : "Failed to send message.");
    } finally {
      setSending(false);
    }
  }

  async function handleApprove(e: React.FormEvent) {
    e.preventDefault();
    if (approving) return;
    setApproving(true);
    setApprovalError(null);
    try {
      const approved = await approvePlan(record.plan_id, {
        approved_by: approverName.trim() || "Campaign Manager",
        asci_acknowledged: asciAck,
        note: approvalNote.trim(),
      });
      onPlanUpdated(approved);
    } catch (err) {
      setApprovalError(err instanceof Error ? err.message : "Could not approve plan.");
    } finally {
      setApproving(false);
    }
  }

  const { asci_reminder: asci } = record;

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
      {/* Conversational Q&A and edits */}
      <section className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 lg:col-span-3 dark:border-slate-800 dark:bg-slate-900">
        <div>
          <div className="flex items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900 dark:text-white">
              <MessageSquare className="h-4 w-4 text-brand-600 dark:text-brand-500" />
              Question & Edit This Plan
            </h2>
            <span className="text-[11px] text-slate-500 dark:text-slate-400">
              All numbers from LightGBM + PuLP
            </span>
          </div>

          <div className="mt-3 flex flex-wrap gap-1.5">
            {QUICK_PROMPTS.map((q) => (
              <button
                key={q}
                type="button"
                disabled={sending}
                onClick={() => void submitChat(q)}
                className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 hover:border-brand-500 hover:bg-brand-50 hover:text-brand-700 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-brand-700/20"
              >
                {q}
              </button>
            ))}
          </div>

          <div className="mt-4 max-h-80 space-y-3 overflow-y-auto pr-1">
            {record.messages.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-200 p-4 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
                Ask about any skipped creator (&ldquo;Why not Aarav Gadgets Hindi?&rdquo;) or edit
                constraints conversationally (&ldquo;Cut the budget to ₹6,00,000&rdquo;, &ldquo;Remove
                PixelBazaar Labs&rdquo;). Every edit records a before/after diff.
              </div>
            ) : (
              record.messages.map((m) => (
                <div
                  key={m.id}
                  className={`rounded-xl p-3 text-xs leading-relaxed ${
                    m.role === "user"
                      ? "ml-8 bg-slate-900 text-white dark:bg-slate-700"
                      : "mr-4 border border-slate-200 bg-slate-50 text-slate-800 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200"
                  }`}
                >
                  <div className="mb-1 text-[10px] font-semibold uppercase opacity-70">
                    {m.role === "user" ? "Manager" : "SpendSaathi Co-Pilot"}
                  </div>
                  <p>{m.content}</p>
                  {m.diff ? (
                    <div className="mt-2 rounded-lg border border-sky-200 bg-sky-50 p-2 font-mono text-[11px] text-sky-950 dark:border-sky-800/70 dark:bg-sky-950/40 dark:text-sky-200">
                      <div>
                        Budget: {formatINR(m.diff.budget_before_inr)} →{" "}
                        {formatINR(m.diff.budget_after_inr)} | Spend:{" "}
                        {formatINR(m.diff.allocated_spend_before_inr)} →{" "}
                        {formatINR(m.diff.allocated_spend_after_inr)}
                      </div>
                      <div>
                        Likely views: {formatCompactViews(m.diff.likely_views_before)} →{" "}
                        {formatCompactViews(m.diff.likely_views_after)} (
                        {m.diff.likely_views_delta >= 0 ? "+" : ""}
                        {formatCompactViews(m.diff.likely_views_delta)})
                      </div>
                      {m.diff.added_creators.length > 0 ? (
                        <div className="text-emerald-700 dark:text-emerald-300">
                          + Added: {m.diff.added_creators.map((c) => c.name).join(", ")}
                        </div>
                      ) : null}
                      {m.diff.dropped_creators.length > 0 ? (
                        <div className="text-rose-700 dark:text-rose-300">
                          − Dropped: {m.diff.dropped_creators.map((c) => c.name).join(", ")}
                        </div>
                      ) : null}
                    </div>
                  ) : null}
                </div>
              ))
            )}
          </div>
        </div>

        <div className="mt-4 space-y-2">
          {chatError ? <ErrorBanner message={chatError} /> : null}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void submitChat(message);
            }}
            className="flex gap-2"
          >
            <input
              type="text"
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="Ask 'Why not ...?' or say 'Cut the budget to ₹6,00,000'..."
              className="flex-1 rounded-xl border border-slate-300 bg-slate-50 px-3.5 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <button
              type="submit"
              disabled={sending || message.trim().length < 2}
              className="inline-flex items-center gap-1.5 rounded-xl bg-brand-600 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
            >
              {sending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
              Send
            </button>
          </form>
        </div>
      </section>

      {/* ASCI Disclosure Reminder & Plan Approval */}
      <section className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 lg:col-span-2 dark:border-slate-800 dark:bg-slate-900">
        <div className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900 dark:text-white">
              <ShieldCheck className="h-4 w-4 text-brand-600 dark:text-brand-500" />
              Approve Plan & ASCI Reminder
            </h2>
            <span
              className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold uppercase ${
                record.status === "approved"
                  ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                  : "bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300"
              }`}
            >
              {record.status}
            </span>
          </div>

          <div className="rounded-xl border border-amber-300/70 bg-amber-50/70 p-3 text-xs text-amber-950 dark:border-amber-800/60 dark:bg-amber-950/25 dark:text-amber-200">
            <div className="font-bold">{asci.authority}</div>
            <p className="mt-1">{asci.applies_when}</p>
            <div className="mt-2 flex flex-wrap gap-1">
              {asci.approved_labels.map((lbl) => (
                <span
                  key={lbl}
                  className="rounded bg-white px-1.5 py-0.5 font-mono text-[11px] font-semibold text-amber-900 dark:bg-slate-900 dark:text-amber-300"
                >
                  {lbl}
                </span>
              ))}
            </div>
            <ul className="mt-2 space-y-1 text-[11px]">
              {asci.youtube_checklist.map((item) => (
                <li key={item} className="flex items-start gap-1.5">
                  <CheckCircle2 className="mt-0.5 h-3 w-3 shrink-0 text-amber-700 dark:text-amber-400" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        {record.status === "approved" && record.approval ? (
          <div className="mt-4 rounded-xl border border-emerald-300 bg-emerald-50 p-3.5 text-xs text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200">
            <div className="font-bold">
              Approved by {record.approval.approved_by}
            </div>
            <div className="mt-0.5 font-mono text-[11px] opacity-80">
              {record.approval.approved_at} · ASCI disclosure confirmed
            </div>
            {record.approval.note ? <p className="mt-1.5">{record.approval.note}</p> : null}
          </div>
        ) : (
          <form onSubmit={handleApprove} className="mt-4 space-y-3">
            <div>
              <label htmlFor="approver-name" className="block text-xs font-medium text-slate-600 dark:text-slate-300">
                Approving Manager
              </label>
              <input
                id="approver-name"
                type="text"
                value={approverName}
                onChange={(e) => setApproverName(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <div>
              <label htmlFor="approval-note" className="block text-xs font-medium text-slate-600 dark:text-slate-300">
                Brief / Compliance Note (optional)
              </label>
              <input
                id="approval-note"
                type="text"
                value={approvalNote}
                onChange={(e) => setApprovalNote(e.target.value)}
                placeholder="Include #Ad in first 2 lines & verbal disclosure..."
                className="mt-1 w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <label className="flex items-start gap-2 text-xs text-slate-700 dark:text-slate-300">
              <input
                type="checkbox"
                checked={asciAck}
                onChange={(e) => setAsciAck(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600"
              />
              <span>
                I acknowledge the ASCI advertising-disclosure requirements and will mandate verbal +
                on-screen + description disclosures in creator briefs.
              </span>
            </label>
            {approvalError ? <ErrorBanner message={approvalError} /> : null}
            <button
              type="submit"
              disabled={approving || !asciAck}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 px-4 py-2.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {approving ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Approving...
                </>
              ) : (
                <>
                  <CheckCircle2 className="h-4 w-4" />
                  Approve Sponsorship Plan
                </>
              )}
            </button>
          </form>
        )}
      </section>
    </div>
  );
}
