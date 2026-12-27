export interface CreatorCheckpoint {
  creator_id: number;
  creator_name: string;
  format_tier: string;
  risk_level: "elevated" | "moderate" | "standard" | string;
  checkpoint_title: string;
  pre_booking_check: string;
  early_signal_to_watch: string;
}

export interface CreatorPredictionItem {
  id: number;
  channel_id: string;
  name: string;
  handle: string;
  niche: string;
  language: string;
  city_region: string;
  subscribers: number;
  estimated_fee_inr: number;
  fee_label: string;
  is_rising: boolean;
  data_source: string;
  audience_fit_tags: string[];
  sponsor_saturation_ratio: number;
  volatility_note: string;
  predicted_low_views: number;
  predicted_likely_views: number;
  predicted_high_views: number;
  predicted_engagement_rate: number;
  baseline_median_10_views: number;
  cpv_likely_inr: number;
  risk_score: number;
  risk_flags: string[];
  why_factors: string[];
  allocated_inr?: number;
  allocation_tier?: string;
  allocation_label?: string;
  expected_engagements?: number;
  is_locked?: boolean;
  is_removed?: boolean;
  goal_fit_reasons?: string[];
  utility_score?: number;
}

export interface ExcludedCreatorReason {
  creator_id: number;
  name: string;
  handle: string;
  subscribers: number;
  estimated_fee_inr: number;
  fee_label: string;
  is_rising: boolean;
  predicted_likely_views: number;
  cpv_likely_inr: number;
  risk_score: number;
  reasons: string[];
  swap_tradeoff_note: string;
}

export interface PlanPayload {
  budget_inr: number;
  reserve_inr: number;
  investable_budget_inr: number;
  allocated_spend_inr: number;
  unallocated_inr: number;
  spend_plus_reserve_inr: number;
  creator_cap_inr: number;
  max_creator_share_pct: number;
  min_rising_share_pct: number;
  actual_rising_spend_inr: number;
  actual_rising_share_pct: number;
  total_predicted_low_views: number;
  total_predicted_likely_views: number;
  total_predicted_high_views: number;
  total_expected_engagements: number;
  blended_cpv_inr: number;
  selected_creators: CreatorPredictionItem[];
  excluded_creators: ExcludedCreatorReason[];
  tradeoffs: string[];
  risks_to_plan: string[];
  creator_checkpoints?: CreatorCheckpoint[];
  data_label: string;
  fee_label: string;
  solver: string;
}

export interface CreatorChangeEntry {
  creator_id: number;
  name: string;
  allocated_before_inr: number;
  allocated_after_inr: number;
  delta_inr: number;
  tier_before: string;
  tier_after: string;
  likely_views_before: number;
  likely_views_after: number;
}

export interface PlanDiff {
  budget_before_inr: number;
  budget_after_inr: number;
  budget_delta_inr: number;
  allocated_spend_before_inr: number;
  allocated_spend_after_inr: number;
  allocated_spend_delta_inr: number;
  reserve_before_inr: number;
  reserve_after_inr: number;
  likely_views_before: number;
  likely_views_after: number;
  likely_views_delta: number;
  creators_before_count: number;
  creators_after_count: number;
  kept_creators?: CreatorChangeEntry[];
  reduced_creators?: CreatorChangeEntry[];
  expanded_creators?: CreatorChangeEntry[];
  added_creators: Array<{
    creator_id: number;
    name: string;
    allocated_inr: number;
    tier_after?: string;
    predicted_likely_views: number;
  }>;
  dropped_creators: Array<{
    creator_id: number;
    name: string;
    allocated_inr: number;
    tier_before?: string;
    predicted_likely_views: number;
  }>;
}

export interface PlanRevision {
  revision_no: number;
  created_at: string;
  instruction: string;
  diff: PlanDiff | null;
}

export interface AsciReminder {
  authority: string;
  applies_when: string;
  approved_labels: string[];
  youtube_checklist: string[];
}

export interface PlanApproval {
  approved_by: string;
  approved_at: string;
  asci_acknowledged: boolean;
  note: string;
}

export interface ChatMessageRecord {
  id: number;
  role: "user" | "assistant";
  content: string;
  diff: PlanDiff | null;
  created_at: string;
}

export interface PlanRecord {
  plan_id: string;
  status: string;
  created_at: string;
  updated_at: string;
  goal_text: string;
  parsed_goal: {
    goal_text: string;
    budget_inr: number;
    target_niches: string[];
    target_languages: string[];
    target_tags: string[];
    reserve_pct: number;
    max_creator_share_pct: number;
    min_rising_share_pct: number;
    risk_aversion: number;
    parser_mode: string;
    interpretation_notes: string[];
    locked_creator_ids?: number[];
    removed_creator_ids?: number[];
  };
  plan: PlanPayload;
  narrative_explanation: string;
  disclaimers: string[];
  asci_reminder: AsciReminder;
  approval: PlanApproval | null;
  diff: PlanDiff | null;
  revisions: PlanRevision[];
  messages: ChatMessageRecord[];
  runtime_mode?: "live_backend" | "offline_fallback";
}

export interface ChatResponse {
  reply: string;
  mutated: boolean;
  diff: PlanDiff | null;
  plan_record: PlanRecord;
}

export interface PlanSummaryRow {
  plan_id: string;
  status: string;
  created_at: string;
  updated_at: string;
  goal_text: string;
  budget_inr: number;
  reserve_inr: number;
  allocated_spend_inr: number;
}

export interface VideoRecord {
  id: number;
  video_id: string;
  creator_id: number;
  title: string;
  published_at: string;
  duration_sec: number;
  topic_category: string;
  is_sponsored: number;
  is_short: number;
  views: number;
  likes: number;
  comments: number;
  data_source: string;
}

export interface CreatorDetailResponse {
  creator: CreatorPredictionItem;
  videos: VideoRecord[];
  data_label: string;
  fee_label: string;
}

export interface AccuracyReport {
  run_id: string;
  trained_at: string;
  split_method: string;
  cutoff_date: string;
  train_rows: number;
  test_rows: number;
  baseline_name: string;
  quantiles: Record<string, number>;
  lightgbm: {
    mae_views: number;
    rmse_views: number;
    mape: number;
  };
  baseline_median_10: {
    mae_views: number;
    rmse_views: number;
    mape: number;
  };
  mae_improvement_vs_baseline_pct: number;
  interval_coverage: number;
  pinball_loss_log1p: Record<string, number>;
  per_creator_test_metrics: Array<{
    creator_id: number;
    creator_name: string;
    test_videos: number;
    lgbm_mae_views: number;
    baseline_mae_views: number;
    interval_coverage: number;
  }>;
  feature_importances: Array<{
    feature: string;
    importance: number;
  }>;
  data_label: string;
}

export interface YouTubeTermsReport {
  checked_at: string;
  safe_for_real_data_training: boolean;
  safe_for_persistent_derived_metrics: boolean;
  conflicts: Array<{
    code: string;
    policy_area: string;
    summary: string;
    impact_on_spendsaathi: string;
    resolution_required: string;
  }>;
  recommendation: string;
}
