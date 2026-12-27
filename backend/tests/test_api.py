"""Step 5 tests: goal reading, plan create/update, creator detail, accuracy, CSV, keyless demo."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.main import app, settings_dep
from app.config import Settings
from app.llm.interpreter import format_inr, parse_inr_amount


def _make_demo_client(tmp_path: Path) -> TestClient:
    db_path = tmp_path / "api_demo.db"
    demo_settings = Settings(
        demo_mode=True,
        db_path=db_path,
        llm_provider="openai_compatible",
        llm_api_key=None,
        llm_base_url="https://api.openai.com/v1",
        llm_model="gpt-4o-mini",
        youtube_api_key=None,
        youtube_api_terms_ack=False,
    )
    app.dependency_overrides[settings_dep] = lambda: demo_settings
    return TestClient(app)


def test_inr_parsing_and_formatting() -> None:
    assert parse_inr_amount("Launch new smartphone in ₹10,00,000 budget") == 1_000_000
    assert parse_inr_amount("Cut the budget to ₹6,00,000") == 600_000
    assert parse_inr_amount("Spend 8.5 lakh on AI coding creators") == 850_000
    assert parse_inr_amount("1.2 cr regional campaign") == 12_000_000
    assert format_inr(1_000_000) == "₹10,00,000"
    assert format_inr(600_000) == "₹6,00,000"


def test_keyless_demo_end_to_end_api_flow(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    client = _make_demo_client(tmp_path)

    try:
        health = client.get("/health")
        assert health.status_code == 200
        h_json = health.json()
        assert h_json["demo_mode"] is True
        assert h_json["has_llm_key"] is False
        assert h_json["data_label"] == "Demo data"
        assert h_json["fee_label"] == "estimate"
        assert h_json["youtube_terms_conflicts_count"] == 3

        # Goal reading
        parsed = client.post(
            "/api/goal/parse",
            json={"goal_text": "Promote our flagship 5G smartphone in Hinglish with ₹10,00,000"},
        )
        assert parsed.status_code == 200
        p_json = parsed.json()
        assert p_json["budget_inr"] == 1_000_000
        assert "smartphones" in p_json["target_niches"]
        assert "Hinglish" in p_json["target_languages"]
        assert p_json["parser_mode"] == "deterministic_demo"

        # Plan creation
        created = client.post(
            "/api/plans",
            json={"goal_text": "Promote our flagship 5G smartphone in Hinglish with ₹10,00,000"},
        )
        assert created.status_code == 200
        plan_resp = created.json()
        plan_id = plan_resp["plan_id"]
        assert plan_resp["status"] == "draft"
        assert plan_resp["plan"]["budget_inr"] == 1_000_000
        assert plan_resp["plan"]["spend_plus_reserve_inr"] <= 1_000_000
        assert len(plan_resp["plan"]["selected_creators"]) >= 3

        # Plan update (cut budget to ₹6,00,000 + verify before/after diff)
        updated = client.patch(
            f"/api/plans/{plan_id}",
            json={"budget_inr": 600_000, "instruction": "Cut the budget to ₹6,00,000"},
        )
        assert updated.status_code == 200
        u_json = updated.json()
        assert u_json["plan"]["budget_inr"] == 600_000
        assert u_json["plan"]["spend_plus_reserve_inr"] <= 600_000
        assert u_json["diff"]["budget_before_inr"] == 1_000_000
        assert u_json["diff"]["budget_after_inr"] == 600_000
        assert u_json["diff"]["budget_delta_inr"] == -400_000

        # Creator list + creator detail
        creators = client.get("/api/creators")
        assert creators.status_code == 200
        first_id = creators.json()["creators"][0]["id"]
        detail = client.get(f"/api/creators/{first_id}")
        assert detail.status_code == 200
        d_json = detail.json()
        assert d_json["data_label"] == "Demo data"
        assert d_json["fee_label"] == "estimate"
        assert len(d_json["videos"]) >= 30

        # Accuracy screen endpoint
        acc = client.get("/api/accuracy")
        assert acc.status_code == 200
        acc_json = acc.json()
        assert acc_json["baseline_name"] == "median_last_10_videos"
        assert acc_json["lightgbm"]["mae_views"] < acc_json["baseline_median_10"]["mae_views"]

        # CSV export
        csv_resp = client.get(f"/api/plans/{plan_id}/export.csv")
        assert csv_resp.status_code == 200
        assert "text/csv" in csv_resp.headers["content-type"]
        rows = list(csv.DictReader(io.StringIO(csv_resp.text)))
        assert len(rows) == len(u_json["plan"]["selected_creators"])
        for row in rows:
            assert row["data_source"] == "Demo data"
            assert row["fee_label"] == "estimate"

        # CORS preflight allows localhost, local LAN, and Vercel/Render frontend origins
        for origin in (
            "http://localhost:3000",
            "http://192.168.56.1:3000",
            "https://spend-saathi.vercel.app",
        ):
            preflight = client.options(
                "/api/plans",
                headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
            )
            assert preflight.status_code == 200
            assert preflight.headers.get("access-control-allow-origin") == origin
    finally:
        app.dependency_overrides.clear()
