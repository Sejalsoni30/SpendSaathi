"""Step 8 integration test: full end-to-end keyless demo walkthrough."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.main import app, settings_dep
from app.config import Settings


def test_full_keyless_demo_walkthrough(tmp_path: Path, monkeypatch) -> None:
    """Exercise every screen's backend workflow end-to-end without LLM or YouTube keys."""
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)

    demo_settings = Settings(
        demo_mode=True,
        db_path=tmp_path / "full_demo.db",
        llm_provider="openai_compatible",
        llm_api_key=None,
        llm_base_url="https://api.openai.com/v1",
        llm_model="gpt-4o-mini",
        youtube_api_key=None,
        youtube_api_terms_ack=False,
    )
    app.dependency_overrides[settings_dep] = lambda: demo_settings
    client = TestClient(app)

    try:
        # 1. Health & compliance audit without keys
        health = client.get("/health").json()
        assert health["demo_mode"] is True
        assert health["has_llm_key"] is False
        assert health["has_youtube_key"] is False
        assert health["data_label"] == "Demo data"
        assert health["fee_label"] == "estimate"

        terms = client.get("/api/compliance/youtube-terms").json()
        assert terms["safe_for_real_data_training"] is False
        assert len(terms["conflicts"]) == 3

        # 2. Home: 1-2 sentence goal prompt -> ₹10,00,000 plan
        create = client.post(
            "/api/plans",
            json={
                "goal_text": (
                    "Launch our new flagship 5G smartphone camera across Indian tech YouTube "
                    "creators in Hindi and Hinglish with a ₹10,00,000 budget."
                )
            },
        )
        assert create.status_code == 200
        plan_doc = create.json()
        plan_id = plan_doc["plan_id"]
        plan = plan_doc["plan"]
        assert plan["budget_inr"] == 1_000_000
        assert plan["spend_plus_reserve_inr"] <= 1_000_000
        assert plan["actual_rising_share_pct"] >= 0.25
        assert len(plan["tradeoffs"]) >= 2
        assert len(plan["risks_to_plan"]) >= 3
        assert len(plan["creator_checkpoints"]) == len(plan["selected_creators"])

        # 3. Chat Q&A: Why not Aarav Gadgets Hindi?
        why_resp = client.post(
            f"/api/plans/{plan_id}/chat",
            json={"message": "Why not Aarav Gadgets Hindi?"},
        )
        assert why_resp.status_code == 200
        assert why_resp.json()["mutated"] is False
        assert "Aarav Gadgets Hindi" in why_resp.json()["reply"]

        # 4. Conversational edit: Cut the budget to ₹6,00,000
        cut_resp = client.post(
            f"/api/plans/{plan_id}/chat",
            json={"message": "Cut the budget to ₹6,00,000"},
        )
        assert cut_resp.status_code == 200
        cut_json = cut_resp.json()
        assert cut_json["mutated"] is True
        diff = cut_json["diff"]
        assert diff["budget_before_inr"] == 1_000_000
        assert diff["budget_after_inr"] == 600_000
        assert diff["budget_delta_inr"] == -400_000
        assert len(diff["kept_creators"]) >= 1
        assert len(diff["reduced_creators"]) >= 1
        assert len(diff["dropped_creators"]) >= 1
        assert cut_json["plan_record"]["plan"]["spend_plus_reserve_inr"] <= 600_000
        assert len(cut_json["plan_record"]["plan"]["creator_checkpoints"]) == len(
            cut_json["plan_record"]["plan"]["selected_creators"]
        )

        # 5. Creator Detail + Compare + Accuracy
        creators_res = client.get("/api/creators").json()
        assert creators_res["count"] == 18
        creator_detail = client.get(f"/api/creators/{creators_res['creators'][0]['id']}").json()
        assert len(creator_detail["videos"]) >= 30

        acc = client.get("/api/accuracy").json()
        assert acc["split_method"] == "chronological_time_split"
        assert acc["baseline_name"] == "median_last_10_videos"

        # 6. ASCI acknowledgment & approval
        approved = client.post(
            f"/api/plans/{plan_id}/approve",
            json={
                "approved_by": "Demo Manager",
                "asci_acknowledged": True,
                "note": "Approved for Q1 launch with mandatory #Ad disclosures.",
            },
        )
        assert approved.status_code == 200
        assert approved.json()["status"] == "approved"

        # 7. CSV export
        csv_res = client.get(f"/api/plans/{plan_id}/export.csv")
        assert csv_res.status_code == 200
        rows = list(csv.DictReader(io.StringIO(csv_res.text)))
        assert len(rows) >= 2
        assert all(r["plan_status"] == "approved" for r in rows)
        assert all(r["data_source"] == "Demo data" for r in rows)
        assert all(r["fee_label"] == "estimate" for r in rows)

        # 8. Reset demo clears saved plans while keeping creators & model intact
        reset_res = client.post("/api/demo/reset")
        assert reset_res.status_code == 200
        assert reset_res.json()["status"] == "reset"
        assert reset_res.json()["creators"] == 18
        assert client.get("/api/plans").json()["plans"] == []
    finally:
        app.dependency_overrides.clear()


def test_offline_llm_failure_falls_back_gracefully(tmp_path: Path) -> None:
    """When LLM_API_KEY is configured but unreachable/offline, deterministic fallback succeeds."""
    broken_llm_settings = Settings(
        demo_mode=True,
        db_path=tmp_path / "llm_offline_fallback.db",
        llm_provider="openai_compatible",
        llm_api_key="invalid-non-secret-test-value",
        llm_base_url="http://127.0.0.1:9/v1",
        llm_model="gpt-4o-mini",
        youtube_api_key=None,
        youtube_api_terms_ack=False,
    )
    app.dependency_overrides[settings_dep] = lambda: broken_llm_settings
    client = TestClient(app)
    try:
        res = client.post(
            "/api/plans",
            json={"goal_text": "Launch flagship 5G smartphone in Hinglish with ₹10,00,000 budget"},
        )
        assert res.status_code == 200
        assert res.json()["parsed_goal"]["parser_mode"] == "deterministic_demo"
        assert res.json()["plan"]["budget_inr"] == 1_000_000
    finally:
        app.dependency_overrides.clear()
