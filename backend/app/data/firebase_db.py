"""Optional Cloud Firestore REST sync for SpendSaathi creators, model runs, and plans.

Credentials (FIREBASE_PROJECT_ID, FIREBASE_API_KEY) are read strictly from
gitignored backend environment variables and are never exposed in responses.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.config import Settings
from app.ml.predictor import ensure_model_ready
from app.optimiser.allocator import load_creator_candidates

FIRESTORE_API_BASE = "https://firestore.googleapis.com/v1"


def to_firestore_value(value: Any) -> dict[str, Any]:
    """Encode a Python JSON-compatible value into Firestore REST Value format."""
    if value is None:
        return {"nullValue": None}
    if isinstance(value, bool):
        return {"booleanValue": value}
    if isinstance(value, int):
        return {"integerValue": str(value)}
    if isinstance(value, float):
        return {"doubleValue": value}
    if isinstance(value, str):
        return {"stringValue": value}
    if isinstance(value, (list, tuple)):
        return {"arrayValue": {"values": [to_firestore_value(item) for item in value]}}
    if isinstance(value, dict):
        return {
            "mapValue": {
                "fields": {str(k): to_firestore_value(v) for k, v in value.items()}
            }
        }
    return {"stringValue": str(value)}


def to_firestore_fields(payload: dict[str, Any]) -> dict[str, Any]:
    """Convert a flat/nested Python dict into a Firestore document ``fields`` object."""
    return {str(k): to_firestore_value(v) for k, v in payload.items()}


def from_firestore_value(wrapped: dict[str, Any]) -> Any:
    """Decode a single Firestore REST Value object back into Python types."""
    if "nullValue" in wrapped:
        return None
    if "booleanValue" in wrapped:
        return bool(wrapped["booleanValue"])
    if "integerValue" in wrapped:
        return int(wrapped["integerValue"])
    if "doubleValue" in wrapped:
        return float(wrapped["doubleValue"])
    if "stringValue" in wrapped:
        return str(wrapped["stringValue"])
    if "arrayValue" in wrapped:
        return [from_firestore_value(v) for v in wrapped["arrayValue"].get("values", [])]
    if "mapValue" in wrapped:
        fields = wrapped["mapValue"].get("fields", {})
        return {k: from_firestore_value(v) for k, v in fields.items()}
    return None


class FirestoreClient:
    """Thin Firestore REST client using project ID + Web API key from environment."""

    def __init__(
        self,
        settings: Settings,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._settings = settings
        self._http_client = http_client

    @property
    def _doc_root(self) -> str:
        pid = self._settings.firebase_project_id or ""
        return f"{FIRESTORE_API_BASE}/projects/{pid}/databases/(default)/documents"

    def check_status(self) -> dict[str, Any]:
        """Verify Firestore configuration and whether the (default) DB is provisioned."""
        if not self._settings.has_firebase_config:
            return {
                "configured": False,
                "provisioned": False,
                "status": "disabled",
                "project_id": self._settings.firebase_project_id,
                "message": "Set FIREBASE_ENABLED=true, FIREBASE_PROJECT_ID, and FIREBASE_API_KEY in .env.",
            }

        pid = self._settings.firebase_project_id
        url = f"{self._doc_root}/creators"
        owns = self._http_client is None
        client = self._http_client or httpx.Client(timeout=10.0)
        try:
            resp = client.get(url, params={"key": self._settings.firebase_api_key, "pageSize": 1})
            if resp.status_code == 200:
                return {
                    "configured": True,
                    "provisioned": True,
                    "status": "connected",
                    "project_id": pid,
                    "message": "Firestore (default) database is reachable.",
                }
            if resp.status_code == 404:
                return {
                    "configured": True,
                    "provisioned": False,
                    "status": "not_provisioned",
                    "project_id": pid,
                    "message": (
                        f"Firestore database (default) does not exist yet for project '{pid}'. "
                        f"Create it in Firebase Console -> Firestore Database -> Create database."
                    ),
                    "setup_url": f"https://console.firebase.google.com/project/{pid}/firestore",
                }
            if resp.status_code in {401, 403}:
                return {
                    "configured": True,
                    "provisioned": True,
                    "status": "permission_denied",
                    "project_id": pid,
                    "message": (
                        "Firestore database exists, but security rules blocked unauthenticated "
                        "API-key access (apply firestore.rules or sign in with Firebase Auth)."
                    ),
                }
            return {
                "configured": True,
                "provisioned": False,
                "status": f"http_{resp.status_code}",
                "project_id": pid,
                "message": f"Unexpected Firestore response ({resp.status_code}).",
            }
        except httpx.HTTPError as exc:
            return {
                "configured": True,
                "provisioned": False,
                "status": "network_error",
                "project_id": pid,
                "message": f"Could not reach Firestore API: {exc.__class__.__name__}",
            }
        finally:
            if owns:
                client.close()

    def upsert_document(
        self,
        collection_path: str,
        doc_id: str,
        payload: dict[str, Any],
        *,
        client: httpx.Client | None = None,
    ) -> None:
        """Create or overwrite one Firestore document via PATCH."""
        url = f"{self._doc_root}/{collection_path}/{doc_id}"
        active_client = client or self._http_client
        owns = active_client is None
        http = active_client or httpx.Client(timeout=12.0)
        try:
            resp = http.patch(
                url,
                params={"key": self._settings.firebase_api_key},
                json={"fields": to_firestore_fields(payload)},
            )
            resp.raise_for_status()
        finally:
            if owns:
                http.close()

    def seed_demo_collections(self) -> dict[str, Any]:
        """Push SQLite demo creators and latest model metrics to Firestore."""
        status = self.check_status()
        if status["status"] != "connected":
            return {"seeded": False, **status}

        metrics = ensure_model_ready(self._settings.db_path)
        creators = load_creator_candidates(self._settings.db_path)

        seeded_creators = 0
        owns = self._http_client is None
        shared_client = self._http_client or httpx.Client(timeout=15.0)
        try:
            for c in creators:
                doc_payload = {
                    "id": int(c["id"]),
                    "channel_id": c["channel_id"],
                    "name": c["name"],
                    "handle": c["handle"],
                    "niche": c["niche"],
                    "language": c["language"],
                    "city_region": c["city_region"],
                    "subscribers": int(c["subscribers"]),
                    "estimated_fee_inr": int(c["estimated_fee_inr"]),
                    "fee_label": c["fee_label"],
                    "is_rising": bool(c["is_rising"]),
                    "data_source": c["data_source"],
                    "audience_fit_tags": c["audience_fit_tags"],
                    "predicted_low_views": int(c["predicted_low_views"]),
                    "predicted_likely_views": int(c["predicted_likely_views"]),
                    "predicted_high_views": int(c["predicted_high_views"]),
                    "predicted_engagement_rate": float(c["predicted_engagement_rate"]),
                    "baseline_median_10_views": int(c["baseline_median_10_views"]),
                    "cpv_likely_inr": float(c["cpv_likely_inr"]),
                    "risk_score": float(c["risk_score"]),
                    "risk_flags": c["risk_flags"],
                    "why_factors": c["why_factors"],
                }
                self.upsert_document("creators", str(c["id"]), doc_payload, client=shared_client)
                seeded_creators += 1

            self.upsert_document(
                "model_runs",
                str(metrics["run_id"]),
                {
                    "run_id": metrics["run_id"],
                    "trained_at": metrics["trained_at"],
                    "cutoff_date": metrics["cutoff_date"],
                    "train_rows": int(metrics["train_rows"]),
                    "test_rows": int(metrics["test_rows"]),
                    "baseline_name": metrics["baseline_name"],
                    "lgbm_mae_views": float(metrics["lightgbm"]["mae_views"]),
                    "baseline_mae_views": float(metrics["baseline_median_10"]["mae_views"]),
                    "interval_coverage": float(metrics["interval_coverage"]),
                    "data_label": metrics["data_label"],
                },
                client=shared_client,
            )
        finally:
            if owns:
                shared_client.close()
        return {
            "seeded": True,
            "status": "connected",
            "project_id": self._settings.firebase_project_id,
            "creators_synced": seeded_creators,
            "model_run_id": metrics["run_id"],
        }

    def sync_plan_snapshot(self, plan_record: dict[str, Any]) -> bool:
        """Best-effort sync of a plan document when Firestore is provisioned."""
        if not self._settings.has_firebase_config:
            return False
        try:
            plan = plan_record["plan"]
            self.upsert_document(
                "plans",
                str(plan_record["plan_id"]),
                {
                    "plan_id": plan_record["plan_id"],
                    "status": plan_record["status"],
                    "created_at": plan_record["created_at"],
                    "updated_at": plan_record["updated_at"],
                    "goal_text": plan_record["goal_text"],
                    "budget_inr": int(plan["budget_inr"]),
                    "reserve_inr": int(plan["reserve_inr"]),
                    "allocated_spend_inr": int(plan["allocated_spend_inr"]),
                    "total_predicted_likely_views": int(plan["total_predicted_likely_views"]),
                    "actual_rising_share_pct": float(plan["actual_rising_share_pct"]),
                    "data_label": plan["data_label"],
                    "fee_label": plan["fee_label"],
                },
            )
            return True
        except httpx.HTTPError:
            return False
