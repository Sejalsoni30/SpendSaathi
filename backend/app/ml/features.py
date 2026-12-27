"""Strictly past-only temporal feature engineering for creator view forecasting.

Every feature for a target video at timestamp ``t`` is derived exclusively
from videos of the same creator published strictly before ``t``, plus static
creator profile attributes and known scheduled upload attributes.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd

NICHE_MAP = {
    "smartphones": 0,
    "laptops_pc": 1,
    "ai_coding": 2,
    "budget_gadgets": 3,
    "audio_wearables": 4,
    "tech_explainers": 5,
}

LANGUAGE_MAP = {
    "Hindi": 0,
    "Hinglish": 1,
    "English": 2,
    "Tamil": 3,
    "Telugu": 4,
}

TOPIC_MAP = {
    "review": 0,
    "comparison": 1,
    "camera_test": 2,
    "unboxing": 3,
    "benchmark": 4,
    "build_guide": 5,
    "tutorial": 6,
    "tool_roundup": 7,
    "deep_dive": 8,
    "roundup": 9,
    "long_term_test": 10,
    "news_analysis": 11,
}

FEATURE_COLUMNS: tuple[str, ...] = (
    "past_median_3_log_views",
    "past_median_5_log_views",
    "past_median_10_log_views",
    "past_mean_10_log_views",
    "past_std_10_log_views",
    "trend_ratio_3_over_10",
    "trend_slope_last_10",
    "past_median_eng_rate_10",
    "past_min_eng_rate_10",
    "past_comment_like_ratio_10",
    "past_sponsored_ratio_10",
    "past_sponsored_effect",
    "days_since_prev_upload",
    "past_upload_cadence_days",
    "video_count_prior",
    "log_subscribers",
    "is_rising_flag",
    "niche_code",
    "language_code",
    "topic_code",
    "is_sponsored",
    "is_short",
    "month_sin",
    "month_cos",
)


def _parse_iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts)


def _linear_slope(values: list[float]) -> float:
    n = len(values)
    if n < 2:
        return 0.0
    x = np.arange(n, dtype=float)
    y = np.asarray(values, dtype=float)
    x_mean = x.mean()
    denom = float(np.sum((x - x_mean) ** 2))
    if denom == 0.0:
        return 0.0
    return float(np.sum((x - x_mean) * (y - y.mean())) / denom)


def build_past_only_features(
    creator: dict[str, Any],
    prior_videos: list[dict[str, Any]],
    *,
    target_published_at: str,
    target_topic: str,
    is_sponsored: int,
    is_short: int,
) -> dict[str, float]:
    """Compute one feature row strictly from ``prior_videos`` published before target time."""
    if len(prior_videos) < 3:
        raise ValueError("At least 3 prior videos are required to compute rolling features.")

    target_dt = _parse_iso(target_published_at)
    # Guard strictly against temporal leakage even if caller passes unsorted/future rows
    ordered_prior = sorted(
        (v for v in prior_videos if _parse_iso(v["published_at"]) < target_dt),
        key=lambda v: v["published_at"],
    )
    if len(ordered_prior) < 3:
        raise ValueError("Fewer than 3 videos strictly before target_published_at.")

    last_3 = ordered_prior[-3:]
    last_5 = ordered_prior[-5:]
    last_10 = ordered_prior[-10:]

    views_3 = [float(v["views"]) for v in last_3]
    views_5 = [float(v["views"]) for v in last_5]
    views_10 = [float(v["views"]) for v in last_10]
    log_views_10 = [math.log1p(v) for v in views_10]

    med_3 = float(np.median(views_3))
    med_5 = float(np.median(views_5))
    med_10 = float(np.median(views_10))

    eng_rates_10 = [
        (float(v["likes"]) + float(v["comments"])) / max(1.0, float(v["views"]))
        for v in last_10
    ]
    comment_like_10 = [
        float(v["comments"]) / max(1.0, float(v["likes"])) for v in last_10
    ]

    sponsored_views = [float(v["views"]) for v in ordered_prior if int(v["is_sponsored"]) == 1]
    organic_views = [float(v["views"]) for v in ordered_prior if int(v["is_sponsored"]) == 0]
    if sponsored_views and organic_views:
        sponsored_effect = float(np.median(sponsored_views) / max(1.0, float(np.median(organic_views))))
        sponsored_effect = float(np.clip(sponsored_effect, 0.5, 1.3))
    else:
        sponsored_effect = 0.85

    prior_dts = [_parse_iso(v["published_at"]) for v in last_10]
    gaps = [
        max(1.0, (prior_dts[i] - prior_dts[i - 1]).total_seconds() / 86400.0)
        for i in range(1, len(prior_dts))
    ]
    days_since_prev = max(1.0, (target_dt - prior_dts[-1]).total_seconds() / 86400.0)
    cadence_days = float(np.median(gaps)) if gaps else 14.0

    angle = 2.0 * math.pi * (target_dt.month / 12.0)

    return {
        "past_median_3_log_views": math.log1p(med_3),
        "past_median_5_log_views": math.log1p(med_5),
        "past_median_10_log_views": math.log1p(med_10),
        "past_mean_10_log_views": float(np.mean(log_views_10)),
        "past_std_10_log_views": float(np.std(log_views_10)),
        "trend_ratio_3_over_10": (med_3 + 1.0) / (med_10 + 1.0),
        "trend_slope_last_10": _linear_slope(log_views_10),
        "past_median_eng_rate_10": float(np.median(eng_rates_10)),
        "past_min_eng_rate_10": float(np.min(eng_rates_10)),
        "past_comment_like_ratio_10": float(np.median(comment_like_10)),
        "past_sponsored_ratio_10": float(np.mean([int(v["is_sponsored"]) for v in last_10])),
        "past_sponsored_effect": sponsored_effect,
        "days_since_prev_upload": days_since_prev,
        "past_upload_cadence_days": cadence_days,
        "video_count_prior": float(len(ordered_prior)),
        "log_subscribers": math.log1p(float(creator["subscribers"])),
        "is_rising_flag": float(int(bool(creator["is_rising"]))),
        "niche_code": float(NICHE_MAP.get(creator["niche"], 0)),
        "language_code": float(LANGUAGE_MAP.get(creator["language"], 0)),
        "topic_code": float(TOPIC_MAP.get(target_topic, 0)),
        "is_sponsored": float(int(is_sponsored)),
        "is_short": float(int(is_short)),
        "month_sin": math.sin(angle),
        "month_cos": math.cos(angle),
    }


def build_training_frame(
    creators_with_videos: list[dict[str, Any]],
    min_prior_videos: int = 10,
) -> pd.DataFrame:
    """Build supervised dataset with strictly past-only features and median-10 baseline."""
    rows: list[dict[str, Any]] = []
    for creator in creators_with_videos:
        videos = sorted(creator["videos"], key=lambda v: v["published_at"])
        for idx in range(min_prior_videos, len(videos)):
            target = videos[idx]
            prior = videos[:idx]
            feats = build_past_only_features(
                creator,
                prior,
                target_published_at=target["published_at"],
                target_topic=target["topic_category"],
                is_sponsored=int(target["is_sponsored"]),
                is_short=int(target["is_short"]),
            )
            baseline_median_10 = float(np.median([float(v["views"]) for v in prior[-10:]]))
            feats["creator_id"] = int(creator["id"])
            feats["creator_name"] = creator["name"]
            feats["video_id"] = target["video_id"]
            feats["published_at"] = target["published_at"]
            feats["target_views"] = float(target["views"])
            feats["target_log_views"] = math.log1p(float(target["views"]))
            feats["baseline_median_10_views"] = baseline_median_10
            rows.append(feats)

    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values("published_at").reset_index(drop=True)
    return df
