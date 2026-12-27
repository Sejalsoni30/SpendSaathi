"""Step 3 tests: past-only features, time split, quantile ordering, and real metrics."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from app.data.database import db_session
from app.data.demo_seed import fetch_creators_with_videos, seed_demo_data
from app.ml.features import build_past_only_features, build_training_frame
from app.ml.predictor import (
    load_latest_metrics,
    score_creator_with_saved_bundle,
    train_and_evaluate,
)


def test_past_only_features_have_zero_future_leakage(tmp_path: Path) -> None:
    db_path = tmp_path / "leakage_test.db"
    seed_demo_data(db_path, reset=True)
    with db_session(db_path) as conn:
        creators = fetch_creators_with_videos(conn)

    creator = creators[0]
    videos = sorted(creator["videos"], key=lambda v: v["published_at"])
    target = videos[15]

    baseline_feats = build_past_only_features(
        creator,
        videos[:15],
        target_published_at=target["published_at"],
        target_topic=target["topic_category"],
        is_sponsored=int(target["is_sponsored"]),
        is_short=int(target["is_short"]),
    )

    # Mutate all videos at or after index 15 with extreme views and likes;
    # past-only feature calculation must remain bit-for-bit identical.
    mutated_videos = copy.deepcopy(videos)
    for idx in range(15, len(mutated_videos)):
        mutated_videos[idx]["views"] = 99_999_999
        mutated_videos[idx]["likes"] = 5_000_000
        mutated_videos[idx]["comments"] = 500_000

    after_mutation_feats = build_past_only_features(
        creator,
        mutated_videos,
        target_published_at=target["published_at"],
        target_topic=target["topic_category"],
        is_sponsored=int(target["is_sponsored"]),
        is_short=int(target["is_short"]),
    )
    assert baseline_feats == after_mutation_feats


def test_chronological_split_and_real_metrics_persistence(tmp_path: Path) -> None:
    db_path = tmp_path / "model_test.db"
    artifact_dir = tmp_path / "artifacts"

    seed_demo_data(db_path, reset=True)
    with db_session(db_path) as conn:
        creators = fetch_creators_with_videos(conn)
    df = build_training_frame(creators, min_prior_videos=10)
    assert len(df) >= 350

    metrics = train_and_evaluate(db_path, artifact_dir=artifact_dir)

    assert metrics["split_method"] == "chronological_time_split"
    assert metrics["baseline_name"] == "median_last_10_videos"
    assert metrics["train_rows"] > 200
    assert metrics["test_rows"] >= 80
    assert metrics["lightgbm"]["mae_views"] > 0
    assert metrics["baseline_median_10"]["mae_views"] > 0
    # LightGBM trained on momentum, topic, and sponsor features should beat naive median-10
    assert metrics["lightgbm"]["mae_views"] < metrics["baseline_median_10"]["mae_views"]
    assert 0.3 <= metrics["interval_coverage"] <= 1.0

    metrics_file = artifact_dir / "model_metrics.json"
    bundle_file = artifact_dir / "lgbm_models.json"
    assert metrics_file.is_file()
    assert bundle_file.is_file()

    saved_json = json.loads(metrics_file.read_text(encoding="utf-8"))
    assert saved_json["run_id"] == metrics["run_id"]
    assert load_latest_metrics(db_path)["run_id"] == metrics["run_id"]

    # Verify DB predictions respect low <= likely <= high and positive CPV
    with db_session(db_path) as conn:
        preds = conn.execute("SELECT * FROM creator_predictions;").fetchall()
        assert len(preds) == len(creators)
        for row in preds:
            assert row["predicted_low_views"] <= row["predicted_likely_views"]
            assert row["predicted_likely_views"] <= row["predicted_high_views"]
            assert row["cpv_likely_inr"] > 0
            assert row["baseline_median_10_views"] > 0

    rescored = score_creator_with_saved_bundle(creators[0], bundle_file)
    assert rescored["low"] <= rescored["likely"] <= rescored["high"]
