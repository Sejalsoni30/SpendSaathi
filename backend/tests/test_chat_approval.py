"""Step 7 tests: conversational Q&A, before/after diffs, approval, and ASCI reminder."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.api.main import app, settings_dep
from app.config import Settings


def _make_demo_client(tmp_path: Path) -> TestClient:
    db_path = tmp_path / "chat_demo.db"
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


def test_conversational_qa_budget_cut_diff_and_asci_approval(tmp_path: Path) -> None:
    client = _make_demo_client(tmp_path)
    try:
        create_res = client.post(
            "/api/plans",
            json={"goal_text": "Launch a flagship 5G smartphone in Hinglish with ₹10,00,000 budget"},
        )
        assert create_res.status_code == 200
        plan_id = create_res.json()["plan_id"]
        assert "asci_reminder" in create_res.json()
        assert "#Ad" in create_res.json()["asci_reminder"]["approved_labels"]

        # Question: Why not Aarav Gadgets Hindi?
        why_res = client.post(
            f"/api/plans/{plan_id}/chat",
            json={"message": "Why not Aarav Gadgets Hindi?"},
        )
        assert why_res.status_code == 200
        why_json = why_res.json()
        assert why_json["mutated"] is False
        assert why_json["diff"] is None
        assert "Aarav Gadgets Hindi" in why_json["reply"]
        assert "cap" in why_json["reply"].lower()

        # Conversational edit: Cut the budget to ₹6,00,000
        cut_res = client.post(
            f"/api/plans/{plan_id}/chat",
            json={"message": "Cut the budget to ₹6,00,000"},
        )
        assert cut_res.status_code == 200
        cut_json = cut_res.json()
        assert cut_json["mutated"] is True
        assert cut_json["diff"]["budget_before_inr"] == 1_000_000
        assert cut_json["diff"]["budget_after_inr"] == 600_000
        assert cut_json["diff"]["budget_delta_inr"] == -400_000
        assert cut_json["plan_record"]["plan"]["spend_plus_reserve_inr"] <= 600_000

        # Conversational creator lock & remove
        lock_res = client.post(
            f"/api/plans/{plan_id}/chat",
            json={"message": "Lock KiranByte Rising"},
        )
        assert lock_res.status_code == 200
        assert lock_res.json()["mutated"] is True
        selected_names = {
            c["name"] for c in lock_res.json()["plan_record"]["plan"]["selected_creators"]
        }
        assert "KiranByte Rising" in selected_names

        # Approval without ASCI acknowledgment must be rejected (422)
        unack_res = client.post(
            f"/api/plans/{plan_id}/approve",
            json={"approved_by": "Sejal", "asci_acknowledged": False},
        )
        assert unack_res.status_code == 422

        # Approval with ASCI acknowledgment succeeds and persists message history
        approve_res = client.post(
            f"/api/plans/{plan_id}/approve",
            json={
                "approved_by": "Sejal",
                "asci_acknowledged": True,
                "note": "Briefs must include #Ad in first 2 lines and 10s verbal disclosure.",
            },
        )
        assert approve_res.status_code == 200
        app_json = approve_res.json()
        assert app_json["status"] == "approved"
        assert app_json["approval"]["approved_by"] == "Sejal"
        assert app_json["approval"]["asci_acknowledged"] is True
        assert len(app_json["messages"]) >= 7
    finally:
        app.dependency_overrides.clear()
