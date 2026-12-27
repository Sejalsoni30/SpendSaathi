"""YouTube Data API v3 collector with mandatory YouTube API Terms conflict gating.

Before collecting, persisting, deriving metrics from, or training ML models on
real YouTube API data, this collector checks current YouTube API Services
Developer Policies (storage 30-day ceiling, derived-metric restrictions, and
the YouTube Video Third-Party Trainability API) and reports conflicts upfront.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

YOUTUBE_DATA_API_BASE = "https://www.googleapis.com/youtube/v3"
YOUTUBE_TRAINABILITY_URL = "https://youtube.googleapis.com/youtube/v3/videoTrainability"
MAX_CACHE_AGE_DAYS = 30


@dataclass(frozen=True)
class TermsConflict:
    code: str
    policy_area: str
    summary: str
    impact_on_spendsaathi: str
    resolution_required: str


@dataclass(frozen=True)
class TermsAuditReport:
    checked_at: str
    safe_for_real_data_training: bool
    safe_for_persistent_derived_metrics: bool
    conflicts: tuple[TermsConflict, ...]
    recommendation: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "checked_at": self.checked_at,
            "safe_for_real_data_training": self.safe_for_real_data_training,
            "safe_for_persistent_derived_metrics": self.safe_for_persistent_derived_metrics,
            "conflicts": [asdict(c) for c in self.conflicts],
            "recommendation": self.recommendation,
        }


class YouTubeTermsConflictError(RuntimeError):
    """Raised when attempting real YouTube ingestion/training with unresolved policy conflicts."""

    def __init__(self, report: TermsAuditReport) -> None:
        self.report = report
        codes = ", ".join(c.code for c in report.conflicts)
        super().__init__(
            f"YouTube API Terms conflicts must be resolved before real-data storage/training: {codes}"
        )


def inspect_terms_conflicts(
    *,
    ephemeral_cache_only: bool = False,
    approved_derived_metrics_exemption: bool = False,
    creator_trainability_all_opted_in: bool = False,
) -> TermsAuditReport:
    """Evaluate current YouTube API Services policies against SpendSaathi workflows."""
    conflicts: list[TermsConflict] = []

    if not ephemeral_cache_only:
        conflicts.append(
            TermsConflict(
                code="YT_STORAGE_30_DAY_LIMIT",
                policy_area="Storage & Caching (Developer Policies III.E.4)",
                summary=(
                    "Public / non-authorized YouTube API metadata may not be retained beyond "
                    "30 calendar days without refreshing or deleting it."
                ),
                impact_on_spendsaathi=(
                    "Retaining >30-day historical snapshots in SQLite for time-split ML training "
                    "violates the 30-day storage rule unless refreshed or exempted."
                ),
                resolution_required=(
                    "Purge/refresh raw YouTube metadata every <=30 days or obtain written "
                    "YouTube analytics/reporting authorization."
                ),
            )
        )

    if not approved_derived_metrics_exemption:
        conflicts.append(
            TermsConflict(
                code="YT_DERIVED_METRICS_RESTRICTION",
                policy_area="Derived Data & Metrics (Developer Policies)",
                summary=(
                    "API Clients must not replace API Data with independently calculated data or "
                    "use API Data to create new or derived data/metrics without permission."
                ),
                impact_on_spendsaathi=(
                    "Computing and storing engagement ratios, trailing view velocities, or "
                    "predicted views from live YouTube Data API payloads requires explicit YouTube "
                    "approval/exemption."
                ),
                resolution_required=(
                    "Secure written YouTube API Services policy approval for derived metrics or "
                    "use authorized creator-supplied first-party exports."
                ),
            )
        )

    if not creator_trainability_all_opted_in:
        conflicts.append(
            TermsConflict(
                code="YT_ML_TRAINING_OPT_IN_REQUIRED",
                policy_area="ML Model Training & videoTrainability.get",
                summary=(
                    "Creators default to permitted=['None'] on YouTube Studio's third-party AI "
                    "training setting; ML training on non-opted-in video data is disallowed."
                ),
                impact_on_spendsaathi=(
                    "Training LightGBM quantile models on live YouTube videos where "
                    "videoTrainability != 'All' (or explicit entity opt-in) violates platform terms."
                ),
                resolution_required=(
                    "Query videoTrainability.get per video and restrict training strictly to "
                    "explicitly opted-in videos or creator-licensed datasets."
                ),
            )
        )

    return TermsAuditReport(
        checked_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        safe_for_real_data_training=len(conflicts) == 0,
        safe_for_persistent_derived_metrics=approved_derived_metrics_exemption,
        conflicts=tuple(conflicts),
        recommendation=(
            "Keep SPENDSAATHI_DEMO_MODE=true with synthetic 'Demo data' unless all listed "
            "YouTube API policy conflicts are explicitly resolved."
        ),
    )


class YouTubeCollector:
    """Terms-gated YouTube Data API v3 & Trainability client."""

    def __init__(
        self,
        api_key: str | None = None,
        terms_acknowledged: bool = False,
        approved_derived_metrics_exemption: bool = False,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._api_key = api_key
        self._terms_acknowledged = terms_acknowledged
        self._approved_derived_metrics_exemption = approved_derived_metrics_exemption
        self._client = http_client

    def audit_before_use(
        self,
        *,
        for_ml_training: bool = True,
        ephemeral_cache_only: bool = False,
        creator_trainability_all_opted_in: bool = False,
    ) -> TermsAuditReport:
        """Return explicit policy conflict report prior to live YouTube collection."""
        return inspect_terms_conflicts(
            ephemeral_cache_only=ephemeral_cache_only,
            approved_derived_metrics_exemption=self._approved_derived_metrics_exemption,
            creator_trainability_all_opted_in=(
                creator_trainability_all_opted_in if for_ml_training else True
            ),
        )

    def check_video_trainability(self, video_id: str) -> dict[str, Any]:
        """Query YouTube's public videoTrainability endpoint (requires no API key)."""
        owns_client = self._client is None
        client = self._client or httpx.Client(timeout=15.0)
        try:
            resp = client.get(YOUTUBE_TRAINABILITY_URL, params={"id": video_id})
            resp.raise_for_status()
            payload = resp.json()
            permitted = payload.get("permitted", ["None"])
            return {
                "video_id": payload.get("videoId", video_id),
                "permitted": permitted,
                "ml_training_allowed": "All" in permitted,
            }
        finally:
            if owns_client:
                client.close()

    def fetch_channel_snapshot(
        self,
        channel_id: str,
        *,
        max_videos: int = 10,
        purpose: str = "ml_training",
    ) -> dict[str, Any]:
        """Fetch live channel + recent video metadata only when policy gates pass.

        By default, ``purpose='ml_training'`` or ``purpose='derived_metrics'`` raises
        ``YouTubeTermsConflictError`` with a structured report so real YouTube data
        is never silently misused. Even for ``purpose='ephemeral_display'``, an
        API key and ``YOUTUBE_API_TERMS_ACK=true`` are required, and a 30-day
        expiry timestamp is attached.
        """
        if purpose in {"ml_training", "derived_metrics"}:
            report = self.audit_before_use(
                for_ml_training=(purpose == "ml_training"),
                ephemeral_cache_only=False,
                creator_trainability_all_opted_in=False,
            )
            if report.conflicts:
                raise YouTubeTermsConflictError(report)

        if not self._terms_acknowledged:
            report = self.audit_before_use(for_ml_training=True)
            raise YouTubeTermsConflictError(report)

        if not self._api_key:
            raise ValueError("YOUTUBE_API_KEY is not configured; use Demo mode instead.")

        owns_client = self._client is None
        client = self._client or httpx.Client(timeout=20.0)
        try:
            ch_resp = client.get(
                f"{YOUTUBE_DATA_API_BASE}/channels",
                params={
                    "part": "snippet,statistics,contentDetails",
                    "id": channel_id,
                    "key": self._api_key,
                },
            )
            ch_resp.raise_for_status()
            ch_items = ch_resp.json().get("items", [])
            if not ch_items:
                raise ValueError(f"Channel not found: {channel_id}")

            channel = ch_items[0]
            uploads_playlist = (
                channel.get("contentDetails", {})
                .get("relatedPlaylists", {})
                .get("uploads")
            )
            videos: list[dict[str, Any]] = []
            if uploads_playlist:
                pl_resp = client.get(
                    f"{YOUTUBE_DATA_API_BASE}/playlistItems",
                    params={
                        "part": "contentDetails",
                        "playlistId": uploads_playlist,
                        "maxResults": min(max_videos, 50),
                        "key": self._api_key,
                    },
                )
                pl_resp.raise_for_status()
                video_ids = [
                    item["contentDetails"]["videoId"]
                    for item in pl_resp.json().get("items", [])
                    if "contentDetails" in item and "videoId" in item["contentDetails"]
                ]
                if video_ids:
                    v_resp = client.get(
                        f"{YOUTUBE_DATA_API_BASE}/videos",
                        params={
                            "part": "snippet,statistics,contentDetails",
                            "id": ",".join(video_ids),
                            "key": self._api_key,
                        },
                    )
                    v_resp.raise_for_status()
                    videos = v_resp.json().get("items", [])

            now = datetime.now(UTC)
            return {
                "channel": channel,
                "videos": videos,
                "data_source": "YouTube Data API v3 (ephemeral cache)",
                "fetched_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "cache_expires_at": (now + timedelta(days=MAX_CACHE_AGE_DAYS)).strftime(
                    "%Y-%m-%dT%H:%M:%SZ"
                ),
            }
        finally:
            if owns_client:
                client.close()
