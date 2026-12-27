import { resolveApiBase as resolveBaseUrl } from "./apiBase";
import {
  buildPlanCsvString,
  offlineApprovePlan,
  offlineChat,
  offlineCreatePlan,
  offlineGetAccuracy,
  offlineGetCreatorDetail,
  offlineGetPlan,
  offlineGetYouTubeTerms,
  offlineListCreators,
  offlineListPlans,
  offlineResetDemo,
  offlineUpdatePlan,
} from "./offlineFallback";
import type {
  AccuracyReport,
  ChatResponse,
  CreatorDetailResponse,
  CreatorPredictionItem,
  PlanRecord,
  PlanSummaryRow,
  YouTubeTermsReport,
} from "./types";

export function resolveApiBase(): string | null {
  return resolveBaseUrl(
    process.env.NEXT_PUBLIC_API_BASE_URL,
    typeof window !== "undefined" ? window.location.hostname : undefined,
    typeof window !== "undefined" ? window.location.protocol : "http:"
  );
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function notifyRuntimeMode(mode: "live_backend" | "offline_fallback") {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("spendsaathi-mode", { detail: mode }));
  }
}

function shouldFallbackToOffline(err: unknown): boolean {
  if (err instanceof ApiError) {
    return err.status >= 500;
  }
  return true;
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const apiBase = resolveApiBase();
  if (!apiBase) {
    throw new Error("No public backend configured; using offline demo fallback.");
  }

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 6000);
  try {
    const res = await fetch(`${apiBase}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
      cache: "no-store",
    });

    if (!res.ok) {
      let message = `Request failed (${res.status})`;
      try {
        const payload = (await res.json()) as { detail?: string };
        if (payload?.detail) {
          message = payload.detail;
        }
      } catch {
        // Fallback to status message
      }
      throw new ApiError(res.status, message);
    }

    notifyRuntimeMode("live_backend");
    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

export async function listPlans(): Promise<{ plans: PlanSummaryRow[] }> {
  try {
    return await requestJson<{ plans: PlanSummaryRow[] }>("/api/plans");
  } catch (err) {
    if (!shouldFallbackToOffline(err)) throw err;
    notifyRuntimeMode("offline_fallback");
    return offlineListPlans();
  }
}

export async function createPlan(body: {
  goal_text: string;
  budget_inr?: number;
  reserve_pct?: number;
  max_creator_share_pct?: number;
  min_rising_share_pct?: number;
}): Promise<PlanRecord> {
  try {
    const rec = await requestJson<PlanRecord>("/api/plans", {
      method: "POST",
      body: JSON.stringify(body),
    });
    return { ...rec, runtime_mode: "live_backend" };
  } catch (err) {
    if (!shouldFallbackToOffline(err)) throw err;
    notifyRuntimeMode("offline_fallback");
    return offlineCreatePlan(body);
  }
}

export async function getPlan(planId: string): Promise<PlanRecord> {
  if (planId.startsWith("offline_")) {
    notifyRuntimeMode("offline_fallback");
    return offlineGetPlan(planId);
  }
  try {
    const rec = await requestJson<PlanRecord>(`/api/plans/${encodeURIComponent(planId)}`);
    return { ...rec, runtime_mode: "live_backend" };
  } catch (err) {
    if (!shouldFallbackToOffline(err)) throw err;
    notifyRuntimeMode("offline_fallback");
    return offlineGetPlan(planId);
  }
}

export async function updatePlan(
  planId: string,
  body: {
    budget_inr?: number;
    reserve_pct?: number;
    max_creator_share_pct?: number;
    min_rising_share_pct?: number;
    lock_creator_id?: number;
    unlock_creator_id?: number;
    remove_creator_id?: number;
    restore_creator_id?: number;
    instruction?: string;
  }
): Promise<PlanRecord> {
  if (planId.startsWith("offline_")) {
    notifyRuntimeMode("offline_fallback");
    return offlineUpdatePlan(planId, body);
  }
  try {
    const rec = await requestJson<PlanRecord>(`/api/plans/${encodeURIComponent(planId)}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    });
    return { ...rec, runtime_mode: "live_backend" };
  } catch (err) {
    if (!shouldFallbackToOffline(err)) throw err;
    notifyRuntimeMode("offline_fallback");
    return offlineUpdatePlan(planId, body);
  }
}

export async function downloadPlanCsv(record: PlanRecord): Promise<void> {
  let csvText = "";
  const apiBase = resolveApiBase();
  if (
    !apiBase ||
    record.plan_id.startsWith("offline_") ||
    record.runtime_mode === "offline_fallback"
  ) {
    csvText = buildPlanCsvString(record);
  } else {
    try {
      const res = await fetch(`${apiBase}/api/plans/${encodeURIComponent(record.plan_id)}/export.csv`);
      if (!res.ok) throw new Error("CSV export error");
      csvText = await res.text();
    } catch {
      csvText = buildPlanCsvString(record);
    }
  }
  const blob = new Blob([csvText], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `spendsaathi-${record.plan_id}.csv`;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

export async function listCreators(): Promise<{
  data_label: string;
  fee_label: string;
  count: number;
  creators: CreatorPredictionItem[];
}> {
  try {
    return await requestJson("/api/creators");
  } catch (err) {
    if (!shouldFallbackToOffline(err)) throw err;
    notifyRuntimeMode("offline_fallback");
    return offlineListCreators();
  }
}

export async function getCreatorDetail(creatorId: string | number): Promise<CreatorDetailResponse> {
  try {
    return await requestJson(`/api/creators/${creatorId}`);
  } catch (err) {
    if (!shouldFallbackToOffline(err)) throw err;
    notifyRuntimeMode("offline_fallback");
    return offlineGetCreatorDetail(creatorId);
  }
}

export async function getAccuracyReport(): Promise<AccuracyReport> {
  try {
    return await requestJson("/api/accuracy");
  } catch (err) {
    if (!shouldFallbackToOffline(err)) throw err;
    notifyRuntimeMode("offline_fallback");
    return offlineGetAccuracy();
  }
}

export async function getYouTubeTermsReport(): Promise<YouTubeTermsReport> {
  try {
    return await requestJson("/api/compliance/youtube-terms");
  } catch (err) {
    if (!shouldFallbackToOffline(err)) throw err;
    notifyRuntimeMode("offline_fallback");
    return offlineGetYouTubeTerms();
  }
}

export async function sendPlanChat(
  planId: string,
  message: string
): Promise<ChatResponse> {
  if (planId.startsWith("offline_")) {
    notifyRuntimeMode("offline_fallback");
    return offlineChat(planId, message);
  }
  try {
    const res = await requestJson<ChatResponse>(`/api/plans/${encodeURIComponent(planId)}/chat`, {
      method: "POST",
      body: JSON.stringify({ message }),
    });
    return {
      ...res,
      plan_record: { ...res.plan_record, runtime_mode: "live_backend" },
    };
  } catch (err) {
    if (!shouldFallbackToOffline(err)) throw err;
    notifyRuntimeMode("offline_fallback");
    return offlineChat(planId, message);
  }
}

export async function approvePlan(
  planId: string,
  body: { approved_by: string; asci_acknowledged: boolean; note?: string }
): Promise<PlanRecord> {
  if (planId.startsWith("offline_")) {
    notifyRuntimeMode("offline_fallback");
    return offlineApprovePlan(planId, body);
  }
  try {
    const rec = await requestJson<PlanRecord>(`/api/plans/${encodeURIComponent(planId)}/approve`, {
      method: "POST",
      body: JSON.stringify(body),
    });
    return { ...rec, runtime_mode: "live_backend" };
  } catch (err) {
    if (!shouldFallbackToOffline(err)) throw err;
    notifyRuntimeMode("offline_fallback");
    return offlineApprovePlan(planId, body);
  }
}

export async function resetDemo(): Promise<{ mode: "live_backend" | "offline_fallback" }> {
  offlineResetDemo();
  try {
    await requestJson("/api/demo/reset", { method: "POST" });
    return { mode: "live_backend" };
  } catch {
    notifyRuntimeMode("offline_fallback");
    return { mode: "offline_fallback" };
  }
}

export interface FirebaseStatusReport {
  configured: boolean;
  provisioned: boolean;
  status: string;
  project_id?: string | null;
  message: string;
  setup_url?: string;
}

export async function getFirebaseStatus(): Promise<FirebaseStatusReport> {
  try {
    return await requestJson<FirebaseStatusReport>("/api/firebase/status");
  } catch {
    return {
      configured: false,
      provisioned: false,
      status: "offline_fallback",
      message: "Backend offline; using local Demo data snapshot.",
    };
  }
}

export async function seedFirebaseDemo(): Promise<
  FirebaseStatusReport & { seeded?: boolean; creators_synced?: number }
> {
  return requestJson("/api/firebase/seed", { method: "POST" });
}
