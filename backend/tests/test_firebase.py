"""Tests for Firebase Firestore database sync, status reporting, and secret safety."""

from __future__ import annotations

from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.api.main import app, settings_dep
from app.config import Settings
from app.data.firebase_db import (
    FirestoreClient,
    from_firestore_value,
    to_firestore_fields,
    to_firestore_value,
)


def test_firestore_value_roundtrip() -> None:
    sample = {
        "name": "KiranByte Rising",
        "subscribers": 118_000,
        "risk_score": 0.46,
        "is_rising": True,
        "tags": ["ai_tools", "developer"],
        "meta": {"fee_label": "estimate", "none_field": None},
    }
    encoded = to_firestore_fields(sample)
    decoded = {k: from_firestore_value(v) for k, v in encoded.items()}
    assert decoded == sample
    assert to_firestore_value("Demo data") == {"stringValue": "Demo data"}


def test_firestore_status_detects_not_provisioned_and_never_exposes_key(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            404,
            json={"error": {"code": 404, "message": "The database (default) does not exist"}},
        )

    settings = Settings(
        demo_mode=True,
        db_path=tmp_path / "fb_test.db",
        llm_provider="openai_compatible",
        llm_api_key=None,
        llm_base_url="https://api.openai.com/v1",
        llm_model="gpt-4o-mini",
        youtube_api_key=None,
        youtube_api_terms_ack=False,
        firebase_enabled=True,
        firebase_project_id="spendsaathi-a72e4",
        firebase_api_key="dummy-firebase-key-for-mock-test",
    )
    client = FirestoreClient(settings, http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    status = client.check_status()
    assert status["configured"] is True
    assert status["provisioned"] is False
    assert status["status"] == "not_provisioned"
    assert "dummy-firebase-key-for-mock-test" not in str(status)


def test_firestore_seed_with_mock_transport(tmp_path: Path) -> None:
    writes: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(200, json={"documents": []})
        if request.method == "PATCH":
            writes.append(request.url.path)
            return httpx.Response(200, json={"name": request.url.path})
        return httpx.Response(404)

    settings = Settings(
        demo_mode=True,
        db_path=tmp_path / "fb_seed.db",
        llm_provider="openai_compatible",
        llm_api_key=None,
        llm_base_url="https://api.openai.com/v1",
        llm_model="gpt-4o-mini",
        youtube_api_key=None,
        youtube_api_terms_ack=False,
        firebase_enabled=True,
        firebase_project_id="spendsaathi-a72e4",
        firebase_api_key="dummy-firebase-key-for-mock-test",
    )
    client = FirestoreClient(settings, http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    res = client.seed_demo_collections()
    assert res["seeded"] is True
    assert res["creators_synced"] == 18
    assert len(writes) == 19  # 18 creators + 1 model_run


def test_firebase_status_endpoint_when_disabled(tmp_path: Path) -> None:
    settings = Settings(
        demo_mode=True,
        db_path=tmp_path / "fb_api.db",
        llm_provider="openai_compatible",
        llm_api_key=None,
        llm_base_url="https://api.openai.com/v1",
        llm_model="gpt-4o-mini",
        youtube_api_key=None,
        youtube_api_terms_ack=False,
        firebase_enabled=False,
        firebase_project_id=None,
        firebase_api_key=None,
    )
    app.dependency_overrides[settings_dep] = lambda: settings
    api_client = TestClient(app)
    try:
        res = api_client.get("/api/firebase/status")
        assert res.status_code == 200
        assert res.json()["status"] == "disabled"
    finally:
        app.dependency_overrides.clear()
