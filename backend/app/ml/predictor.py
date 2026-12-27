"""Time-split LightGBM quantile forecasting & creator prediction persistence."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import (
    mean_absolute_error,
    mean_absolute_percentage_error,
    root_mean_squared_error,
)

from app.data.database import db_session
from app.data.demo_seed import REFERENCE_NOW, fetch_creators_with_videos, seed_demo_data
from app.ml.features import FEATURE_COLUMNS, build_past_only_features, build_training_frame

QUANTILES = {
    "low": 0.10,
    "likely": 0.50,
    "high": 0.90,
}
DEFAULT_ARTIFACT_DIR = Path(__file__).resolve().parents[2] / "artifacts"


def _compute_regression_metrics(
    y_true: np.ndarray, y_pred: np.ndarray
) -> dict[str, float]:
    return {
        "mae_views": round(float(mean_absolute_error(y_true, y_pred)), 2),
        "rmse_views": round(float(root_mean_squared_error(y_true, y_pred)), 2),
        "mape": round(float(mean_absolute_percentage_error(y_true, y_pred)), 4),
    }


def _pinball_loss(y_true: np.ndarray, y_pred: np.ndarray, alpha: float) -> float:
    diff = y_true - y_pred
    loss = np.maximum(alpha * diff, (alpha - 1.0) * diff)
    return float(np.mean(loss))


def _fit_quantile_booster(
    x_train: pd.DataFrame,
    y_train: np.ndarray,
    alpha: float,
) -> lgb.LGBMRegressor:
    model = lgb.LGBMRegressor(
        objective="quantile",
        alpha=alpha,
        n_estimators=110,
        learning_rate=0.045,
        num_leaves=10,
        max_depth=4,
        min_child_samples=10,
        subsample=0.85,
        subsample_freq=1,
        colsample_bytree=0.85,
        reg_alpha=0.1,
        reg_lambda=0.3,
        random_state=42,
        verbose=-1,
    )
    model.fit(x_train, y_train)
    return model


def _build_creator_risk_and_why(
    creator: dict[str, Any],
    feats: dict[str, float],
    pred_low: int,
    pred_likely: int,
    pred_high: int,
    baseline_med_10: int,
) -> tuple[float, list[str], list[str]]:
    """Produce cautious, non-deterministic risk signals and model-grounded drivers."""
    risk_flags: list[str] = []
    why_factors: list[str] = []

    trend_ratio = feats["trend_ratio_3_over_10"]
    slope = feats["trend_slope_last_10"]
    eng_rate = feats["past_median_eng_rate_10"]
    min_eng = feats["past_min_eng_rate_10"]
    volatility = feats["past_std_10_log_views"]
    sponsor_ratio = feats["past_sponsored_ratio_10"]

    risk_score = 0.20

    if trend_ratio >= 1.12 or slope > 0.015:
        why_factors.append(
            f"Recent 3-video momentum is {round((trend_ratio - 1.0) * 100, 1):+.1f}% "
            "above their 10-video median."
        )
    elif trend_ratio <= 0.90 or slope < -0.012:
        risk_score += 0.22
        risk_flags.append(
            f"Cooling view trend: last 3 videos trail the 10-video median "
            f"({round((trend_ratio - 1.0) * 100, 1):+.1f}%)."
        )

    if eng_rate >= 0.05:
        why_factors.append(
            f"Strong historical engagement ({eng_rate * 100:.1f}% median likes+comments/views)."
        )
    elif eng_rate < 0.025:
        risk_score += 0.22
        risk_flags.append(
            f"Muted historical engagement rate ({eng_rate * 100:.2f}% median over last 10 videos)."
        )

    if volatility >= 0.30 or (eng_rate > 0 and min_eng / eng_rate < 0.45):
        risk_score += 0.26
        risk_flags.append(
            "Irregular view spikes with lower engagement depth observed in recent uploads — "
            "review manually (indicator only, not proof of fraud)."
        )

    if sponsor_ratio >= 0.30:
        risk_score += 0.14
        risk_flags.append(
            f"High recent sponsorship frequency ({round(sponsor_ratio * 100)}% of last 10 videos)."
        )
    else:
        why_factors.append(
            f"Healthy sponsor spacing ({round(sponsor_ratio * 100)}% sponsored in last 10 uploads)."
        )

    if bool(creator["is_rising"]):
        why_factors.append(
            "Rising Indian tech channel with lower fee estimate relative to expected views."
        )

    spread_ratio = (pred_high - pred_low) / max(1, pred_likely)
    if spread_ratio > 0.95:
        risk_score += 0.10
        risk_flags.append(
            f"Wide prediction interval ({pred_low:,} to {pred_high:,} views); "
            "deliverable timing or topic match can move outcome."
        )

    why_factors.append(
        f"LightGBM likely forecast is {pred_likely:,} views vs. {baseline_med_10:,} "
        "trailing 10-video median."
    )

    return round(min(0.95, risk_score), 3), risk_flags, why_factors


def train_and_evaluate(
    db_path: Path,
    *,
    artifact_dir: Path | None = None,
    test_fraction: float = 0.25,
    ensure_seeded: bool = True,
) -> dict[str, Any]:
    """Train time-split LightGBM quantile models, compare vs median-10, and save real metrics."""
    if ensure_seeded:
        seed_demo_data(db_path, reset=False)

    out_dir = artifact_dir or DEFAULT_ARTIFACT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    with db_session(db_path) as conn:
        creators = fetch_creators_with_videos(conn)

    df = build_training_frame(creators, min_prior_videos=10)
    if len(df) < 40:
        raise ValueError("Insufficient historical rows for chronological split.")

    split_idx = max(20, int(len(df) * (1.0 - test_fraction)))
    split_idx = min(split_idx, len(df) - 10)

    # Ensure clean timestamp boundary so no test timestamp equals a train timestamp
    cutoff_date = str(df.iloc[split_idx]["published_at"])
    train_df = df[df["published_at"] < cutoff_date].copy()
    test_df = df[df["published_at"] >= cutoff_date].copy()
    if train_df.empty or test_df.empty:
        train_df = df.iloc[:split_idx].copy()
        test_df = df.iloc[split_idx:].copy()
        cutoff_date = str(test_df.iloc[0]["published_at"])

    x_train = train_df[list(FEATURE_COLUMNS)]
    y_train = train_df["target_log_views"].to_numpy()
    x_test = test_df[list(FEATURE_COLUMNS)]
    y_test_views = test_df["target_views"].to_numpy()
    baseline_test_views = test_df["baseline_median_10_views"].to_numpy()

    models: dict[str, lgb.LGBMRegressor] = {}
    preds_views: dict[str, np.ndarray] = {}
    for band, alpha in QUANTILES.items():
        model = _fit_quantile_booster(x_train, y_train, alpha)
        models[band] = model
        raw_log_pred = model.predict(x_test)
        preds_views[band] = np.maximum(1_000.0, np.expm1(raw_log_pred))

    # Enforce monotonic quantiles on test set
    low_arr = np.minimum(preds_views["low"], preds_views["likely"])
    high_arr = np.maximum(preds_views["high"], preds_views["likely"])
    likely_arr = preds_views["likely"]

    lgbm_metrics = _compute_regression_metrics(y_test_views, likely_arr)
    baseline_metrics = _compute_regression_metrics(y_test_views, baseline_test_views)

    mae_improvement_pct = round(
        ((baseline_metrics["mae_views"] - lgbm_metrics["mae_views"])
         / max(1.0, baseline_metrics["mae_views"]))
        * 100.0,
        2,
    )
    coverage_70 = round(
        float(np.mean((y_test_views >= low_arr) & (y_test_views <= high_arr))),
        4,
    )
    pinball_losses = {
        band: round(
            _pinball_loss(
                test_df["target_log_views"].to_numpy(),
                np.log1p(preds_views[band]),
                alpha,
            ),
            4,
        )
        for band, alpha in QUANTILES.items()
    }

    # Per-creator held-out error breakdown for Accuracy screen
    test_eval_df = test_df[["creator_id", "creator_name", "target_views", "baseline_median_10_views"]].copy()
    test_eval_df["pred_likely"] = likely_arr
    test_eval_df["pred_low"] = low_arr
    test_eval_df["pred_high"] = high_arr

    per_creator_eval: list[dict[str, Any]] = []
    for cid, grp in test_eval_df.groupby("creator_id"):
        y_c = grp["target_views"].to_numpy()
        p_c = grp["pred_likely"].to_numpy()
        b_c = grp["baseline_median_10_views"].to_numpy()
        per_creator_eval.append(
            {
                "creator_id": int(cid),
                "creator_name": str(grp["creator_name"].iloc[0]),
                "test_videos": len(grp),
                "lgbm_mae_views": round(float(mean_absolute_error(y_c, p_c)), 1),
                "baseline_mae_views": round(float(mean_absolute_error(y_c, b_c)), 1),
                "interval_coverage": round(
                    float(np.mean((y_c >= grp["pred_low"]) & (y_c <= grp["pred_high"]))), 3
                ),
            }
        )

    importances_raw = models["likely"].feature_importances_
    total_imp = max(1.0, float(np.sum(importances_raw)))
    feature_importances = sorted(
        [
            {
                "feature": feat,
                "importance": round(float(val / total_imp), 4),
            }
            for feat, val in zip(FEATURE_COLUMNS, importances_raw, strict=True)
        ],
        key=lambda item: item["importance"],
        reverse=True,
    )

    run_id = f"run_{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}_{uuid.uuid4().hex[:6]}"
    trained_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    metrics_payload: dict[str, Any] = {
        "run_id": run_id,
        "trained_at": trained_at,
        "split_method": "chronological_time_split",
        "cutoff_date": cutoff_date,
        "train_rows": len(train_df),
        "test_rows": len(test_df),
        "baseline_name": "median_last_10_videos",
        "quantiles": QUANTILES,
        "lightgbm": lgbm_metrics,
        "baseline_median_10": baseline_metrics,
        "mae_improvement_vs_baseline_pct": mae_improvement_pct,
        "interval_coverage": coverage_70,
        "pinball_loss_log1p": pinball_losses,
        "per_creator_test_metrics": per_creator_eval,
        "feature_importances": feature_importances[:12],
        "data_label": "Demo data (synthetic Indian tech YouTube creators)",
    }

    metrics_path = out_dir / "model_metrics.json"
    metrics_path.write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")

    bundle_path = out_dir / "lgbm_models.json"
    bundle_payload = {
        "run_id": run_id,
        "feature_columns": list(FEATURE_COLUMNS),
        "boosters": {
            band: model.booster_.model_to_string() for band, model in models.items()
        },
    }
    bundle_path.write_text(json.dumps(bundle_payload), encoding="utf-8")

    # Predict next sponsored campaign video per creator using all past data up to REFERENCE_NOW
    upcoming_ts = (REFERENCE_NOW + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    creator_preds: list[dict[str, Any]] = []
    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO model_runs (
                run_id, trained_at, cutoff_date, train_rows, test_rows,
                baseline_name, metrics_json, feature_importances_json, artifact_path
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                trained_at,
                cutoff_date,
                len(train_df),
                len(test_df),
                "median_last_10_videos",
                json.dumps(metrics_payload),
                json.dumps(feature_importances),
                str(metrics_path),
            ),
        )

        for creator in creators:
            videos = sorted(creator["videos"], key=lambda v: v["published_at"])
            feats = build_past_only_features(
                creator,
                videos,
                target_published_at=upcoming_ts,
                target_topic="review",
                is_sponsored=1,
                is_short=0,
            )
            x_row = pd.DataFrame([feats])[list(FEATURE_COLUMNS)]
            raw_low = float(np.expm1(models["low"].predict(x_row)[0]))
            raw_likely = float(np.expm1(models["likely"].predict(x_row)[0]))
            raw_high = float(np.expm1(models["high"].predict(x_row)[0]))

            pred_likely = max(1_000, round(raw_likely))
            pred_low = max(1_000, min(pred_likely, round(raw_low)))
            pred_high = max(pred_likely, round(raw_high))

            baseline_med_10 = max(
                1_000, round(float(np.median([float(v["views"]) for v in videos[-10:]])))
            )
            eng_rate = round(float(feats["past_median_eng_rate_10"]) * 0.90, 4)
            cpv_likely = round(float(creator["estimated_fee_inr"]) / max(1, pred_likely), 2)
            risk_score, risk_flags, why_factors = _build_creator_risk_and_why(
                creator,
                feats,
                pred_low,
                pred_likely,
                pred_high,
                baseline_med_10,
            )

            conn.execute(
                """
                INSERT INTO creator_predictions (
                    run_id, creator_id, predicted_low_views, predicted_likely_views,
                    predicted_high_views, predicted_engagement_rate,
                    baseline_median_10_views, cpv_likely_inr,
                    risk_score, risk_flags_json, why_factors_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    creator["id"],
                    pred_low,
                    pred_likely,
                    pred_high,
                    eng_rate,
                    baseline_med_10,
                    cpv_likely,
                    risk_score,
                    json.dumps(risk_flags),
                    json.dumps(why_factors),
                ),
            )
            creator_preds.append(
                {
                    "creator_id": creator["id"],
                    "name": creator["name"],
                    "predicted_low_views": pred_low,
                    "predicted_likely_views": pred_likely,
                    "predicted_high_views": pred_high,
                    "baseline_median_10_views": baseline_med_10,
                    "cpv_likely_inr": cpv_likely,
                    "risk_score": risk_score,
                }
            )

    metrics_payload["creator_forecasts_count"] = len(creator_preds)
    return metrics_payload


def load_latest_metrics(db_path: Path) -> dict[str, Any] | None:
    """Fetch the most recent model run metrics from SQLite."""
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT metrics_json FROM model_runs ORDER BY id DESC LIMIT 1;"
        ).fetchone()
        if not row:
            return None
        return json.loads(row["metrics_json"])


def ensure_model_ready(db_path: Path, artifact_dir: Path | None = None) -> dict[str, Any]:
    """Return existing latest model metrics or run training if none exist yet."""
    seed_demo_data(db_path, reset=False)
    existing = load_latest_metrics(db_path)
    if existing is not None:
        return existing
    return train_and_evaluate(db_path, artifact_dir=artifact_dir, ensure_seeded=False)


def score_creator_with_saved_bundle(
    creator: dict[str, Any],
    bundle_path: Path,
    *,
    target_topic: str = "review",
) -> dict[str, int]:
    """Load saved LightGBM text boosters and forecast low/likely/high views."""
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    cols = bundle["feature_columns"]
    upcoming_ts = (REFERENCE_NOW + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    feats = build_past_only_features(
        creator,
        creator["videos"],
        target_published_at=upcoming_ts,
        target_topic=target_topic,
        is_sponsored=1,
        is_short=0,
    )
    x_row = pd.DataFrame([feats])[cols]
    preds: dict[str, float] = {}
    for band, model_str in bundle["boosters"].items():
        booster = lgb.Booster(model_str=model_str)
        preds[band] = float(np.expm1(booster.predict(x_row)[0]))
    likely = max(1_000, round(preds["likely"]))
    low = max(1_000, min(likely, round(preds["low"])))
    high = max(likely, round(preds["high"]))
    return {"low": low, "likely": likely, "high": high}
