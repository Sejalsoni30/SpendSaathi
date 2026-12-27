"""Step 2 tests: SQLite schema, demo seed labels/data, and YouTube Terms gate."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import httpx
import pytest

from app.data.database import db_session, init_db
from app.data.demo_seed import (
    CREATOR_ARCHETYPES,
    DEMO_DATA_LABEL,
    FEE_ESTIMATE_LABEL,
    fetch_creators_with_videos,
    seed_demo_data,
)
from app.data.youtube_collector import (
    YouTubeCollector,
    YouTubeTermsConflictError,
    inspect_terms_conflicts,
)


def test_schema_and_demo_seed_labels(tmp_path: Path) -> None:
    db_path = tmp_path / "test_spendsaathi.db"
    summary = seed_demo_data(db_path, reset=True)
    assert summary["creators"] == len(CREATOR_ARCHETYPES)
    assert summary["videos"] >= 500
    assert summary["seeded"] == 1

    # Idempotent re-seed without reset should not duplicate rows
    second = seed_demo_data(db_path, reset=False)
    assert second["seeded"] == 0
    assert second["creators"] == len(CREATOR_ARCHETYPES)

    with db_session(db_path) as conn:
        creators = fetch_creators_with_videos(conn)
        assert len(creators) == len(CREATOR_ARCHETYPES)
        rising = [c for c in creators if c["is_rising"]]
        assert len(rising) >= 4
        for creator in creators:
            assert creator["data_source"] == DEMO_DATA_LABEL
            assert creator["fee_label"] == FEE_ESTIMATE_LABEL
            assert creator["estimated_fee_inr"] > 0
            assert len(creator["videos"]) >= 30
            # Verify chronological ordering
            dates = [v["published_at"] for v in creator["videos"]]
            assert dates == sorted(dates)
            for video in creator["videos"]:
                assert video["data_source"] == DEMO_DATA_LABEL
                assert video["views"] > 0


def test_init_db_enforces_foreign_keys(tmp_path: Path) -> None:
    db_path = tmp_path / "fk_test.db"
    init_db(db_path)
    with db_session(db_path) as conn, pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
                INSERT INTO videos (
                    video_id, creator_id, title, published_at, duration_sec,
                    topic_category, is_sponsored, is_short, views, likes, comments
                ) VALUES ('v1', 99999, 'Missing Creator', '2026-01-01T00:00:00Z',
                    600, 'review', 0, 0, 1000, 50, 5)
                """
        )


def test_youtube_terms_audit_reports_all_three_conflicts() -> None:
    report = inspect_terms_conflicts()
    assert report.safe_for_real_data_training is False
    assert report.safe_for_persistent_derived_metrics is False
    codes = {c.code for c in report.conflicts}
    assert codes == {
        "YT_STORAGE_30_DAY_LIMIT",
        "YT_DERIVED_METRICS_RESTRICTION",
        "YT_ML_TRAINING_OPT_IN_REQUIRED",
    }


def test_youtube_collector_blocks_training_and_derived_metrics_before_real_data() -> None:
    collector = YouTubeCollector(api_key="dummy-non-secret-test", terms_acknowledged=True)
    with pytest.raises(YouTubeTermsConflictError) as exc_info:
        collector.fetch_channel_snapshot("UC_ANY", purpose="ml_training")
    assert len(exc_info.value.report.conflicts) == 3

    with pytest.raises(YouTubeTermsConflictError):
        collector.fetch_channel_snapshot("UC_ANY", purpose="derived_metrics")


def test_youtube_trainability_and_ephemeral_snapshot_with_mock_transport() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if "videoTrainability" in str(request.url):
            return httpx.Response(
                200,
                json={"videoId": "abc123", "kind": "youtube#videoTrainability", "permitted": ["None"]},
            )
        if request.url.path.endswith("/channels"):
            return httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "id": "UC_TEST",
                            "snippet": {"title": "Test Channel"},
                            "statistics": {"subscriberCount": "10000"},
                            "contentDetails": {"relatedPlaylists": {"uploads": "UU_TEST"}},
                        }
                    ]
                },
            )
        if request.url.path.endswith("/playlistItems"):
            return httpx.Response(
                200, json={"items": [{"contentDetails": {"videoId": "vid1"}}]}
            )
        if request.url.path.endswith("/videos"):
            return httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "id": "vid1",
                            "snippet": {"title": "Phone Review", "publishedAt": "2026-12-01T10:00:00Z"},
                            "statistics": {"viewCount": "5000", "likeCount": "250", "commentCount": "30"},
                            "contentDetails": {"duration": "PT10M"},
                        }
                    ]
                },
            )
        return httpx.Response(404)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    collector = YouTubeCollector(
        api_key="test-key-value",
        terms_acknowledged=True,
        http_client=client,
    )
    trainability = collector.check_video_trainability("abc123")
    assert trainability["permitted"] == ["None"]
    assert trainability["ml_training_allowed"] is False

    snapshot = collector.fetch_channel_snapshot("UC_TEST", purpose="ephemeral_display")
    assert snapshot["channel"]["id"] == "UC_TEST"
    assert len(snapshot["videos"]) == 1
    assert "cache_expires_at" in snapshot
