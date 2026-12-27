import type {
  AccuracyReport,
  ChatResponse,
  CreatorDetailResponse,
  CreatorPredictionItem,
  PlanRecord,
  PlanSummaryRow,
  YouTubeTermsReport,
} from "./types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/+$/, "") || "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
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

  return (await res.json()) as T;
}

export async function listPlans(): Promise<{ plans: PlanSummaryRow[] }> {
  return requestJson<{ plans: PlanSummaryRow[] }>("/api/plans");
}

export async function createPlan(body: {
  goal_text: string;
  budget_inr?: number;
  reserve_pct?: number;
  max_creator_share_pct?: number;
  min_rising_share_pct?: number;
}): Promise<PlanRecord> {
  return requestJson<PlanRecord>("/api/plans", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function getPlan(planId: string): Promise<PlanRecord> {
  return requestJson<PlanRecord>(`/api/plans/${encodeURIComponent(planId)}`);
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
  return requestJson<PlanRecord>(`/api/plans/${encodeURIComponent(planId)}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export function getPlanCsvUrl(planId: string): string {
  return `${API_BASE}/api/plans/${encodeURIComponent(planId)}/export.csv`;
}

export async function listCreators(): Promise<{
  data_label: string;
  fee_label: string;
  count: number;
  creators: CreatorPredictionItem[];
}> {
  return requestJson("/api/creators");
}

export async function getCreatorDetail(creatorId: string | number): Promise<CreatorDetailResponse> {
  return requestJson(`/api/creators/${creatorId}`);
}

export async function getAccuracyReport(): Promise<AccuracyReport> {
  return requestJson("/api/accuracy");
}

export async function getYouTubeTermsReport(): Promise<YouTubeTermsReport> {
  return requestJson("/api/compliance/youtube-terms");
}

export async function sendPlanChat(
  planId: string,
  message: string
): Promise<ChatResponse> {
  return requestJson<ChatResponse>(`/api/plans/${encodeURIComponent(planId)}/chat`, {
    method: "POST",
    body: JSON.stringify({ message }),
  });
}

export async function approvePlan(
  planId: string,
  body: { approved_by: string; asci_acknowledged: boolean; note?: string }
): Promise<PlanRecord> {
  return requestJson<PlanRecord>(`/api/plans/${encodeURIComponent(planId)}/approve`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}
