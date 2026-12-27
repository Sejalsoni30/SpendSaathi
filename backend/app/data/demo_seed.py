"""Deterministic synthetic Indian tech YouTube creator demo dataset.

Every synthetic record is labeled ``data_source = "Demo data"`` and every
creator sponsorship fee is labeled ``fee_label = "estimate"``.
"""

from __future__ import annotations

import json
import math
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

from app.data.database import db_session, init_db

DEMO_DATA_LABEL = "Demo data"
FEE_ESTIMATE_LABEL = "estimate"
REFERENCE_NOW = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)


@dataclass(frozen=True)
class CreatorArchetype:
    channel_id: str
    name: str
    handle: str
    niche: str
    language: str
    city_region: str
    subscribers: int
    estimated_fee_inr: int
    is_rising: bool
    audience_fit_tags: tuple[str, ...]
    base_views: float
    trend_per_video: float
    engagement_base: float
    noise_sigma: float
    sponsor_prob: float
    spike_prob: float
    spike_engagement_drop: float
    upload_interval_days: int
    video_count: int
    volatility_note: str


CREATOR_ARCHETYPES: tuple[CreatorArchetype, ...] = (
    CreatorArchetype(
        channel_id="UC_DEMO_IN_TECH_01",
        name="Aarav Gadgets Hindi",
        handle="@AaravGadgets",
        niche="smartphones",
        language="Hindi",
        city_region="Delhi NCR",
        subscribers=2_850_000,
        estimated_fee_inr=420_000,
        is_rising=False,
        audience_fit_tags=("smartphones", "mass_market", "flagship", "unboxing"),
        base_views=240_000,
        trend_per_video=-0.024,  # Big sub count, but declining view trend
        engagement_base=0.026,
        noise_sigma=0.22,
        sponsor_prob=0.40,
        spike_prob=0.05,
        spike_engagement_drop=0.65,
        upload_interval_days=14,
        video_count=34,
        volatility_note="High subscriber count masks gradual view decline and high sponsor frequency.",
    ),
    CreatorArchetype(
        channel_id="UC_DEMO_IN_TECH_02",
        name="PixelBazaar Labs",
        handle="@PixelBazaar",
        niche="smartphones",
        language="Hinglish",
        city_region="Bengaluru",
        subscribers=780_000,
        estimated_fee_inr=210_000,
        is_rising=False,
        audience_fit_tags=("smartphones", "camera_tests", "flagship", "comparisons"),
        base_views=175_000,
        trend_per_video=0.008,
        engagement_base=0.044,
        noise_sigma=0.14,
        sponsor_prob=0.18,
        spike_prob=0.04,
        spike_engagement_drop=0.85,
        upload_interval_days=13,
        video_count=34,
        volatility_note="Consistent long-term comparison views; brand-integration penalty is mild.",
    ),
    CreatorArchetype(
        channel_id="UC_DEMO_IN_TECH_03",
        name="Rohan Benchmarks",
        handle="@RohanBenchmarks",
        niche="laptops_pc",
        language="English",
        city_region="Pune",
        subscribers=410_000,
        estimated_fee_inr=165_000,
        is_rising=False,
        audience_fit_tags=("laptops", "pc_builds", "developer", "students"),
        base_views=122_000,
        trend_per_video=0.011,
        engagement_base=0.049,
        noise_sigma=0.16,
        sponsor_prob=0.15,
        spike_prob=0.03,
        spike_engagement_drop=0.90,
        upload_interval_days=15,
        video_count=32,
        volatility_note="Strong buyer intent on thermal & battery benchmarks; slower upload cadence.",
    ),
    CreatorArchetype(
        channel_id="UC_DEMO_IN_TECH_04",
        name="KiranByte Rising",
        handle="@KiranByte",
        niche="ai_coding",
        language="Hinglish",
        city_region="Hyderabad",
        subscribers=118_000,
        estimated_fee_inr=58_000,
        is_rising=True,
        audience_fit_tags=("ai_tools", "developer", "laptops", "productivity"),
        base_views=42_000,
        trend_per_video=0.036,  # Strong genuine upward trajectory
        engagement_base=0.064,
        noise_sigma=0.17,
        sponsor_prob=0.10,
        spike_prob=0.04,
        spike_engagement_drop=0.90,
        upload_interval_days=12,
        video_count=34,
        volatility_note="Rising creator: smaller subscriber base but rapid recent growth and active comments.",
    ),
    CreatorArchetype(
        channel_id="UC_DEMO_IN_TECH_05",
        name="Neha Budget Tech",
        handle="@NehaBudgetTech",
        niche="budget_gadgets",
        language="Hindi",
        city_region="Jaipur",
        subscribers=165_000,
        estimated_fee_inr=68_000,
        is_rising=True,
        audience_fit_tags=("budget_smartphones", "students", "accessories", "mass_market"),
        base_views=55_000,
        trend_per_video=0.030,
        engagement_base=0.058,
        noise_sigma=0.15,
        sponsor_prob=0.12,
        spike_prob=0.04,
        spike_engagement_drop=0.88,
        upload_interval_days=12,
        video_count=34,
        volatility_note="High value-for-money focus under ₹25k; sensitive to festive sale timing.",
    ),
    CreatorArchetype(
        channel_id="UC_DEMO_IN_TECH_06",
        name="FlashHype Tech",
        handle="@FlashHypeTech",
        niche="smartphones",
        language="Hindi",
        city_region="Mumbai",
        subscribers=980_000,
        estimated_fee_inr=245_000,
        is_rising=False,
        audience_fit_tags=("smartphones", "giveaways", "unboxing"),
        base_views=115_000,
        trend_per_video=-0.010,
        engagement_base=0.016,
        noise_sigma=0.38,
        sponsor_prob=0.36,
        spike_prob=0.22,  # Frequent view spikes with sharp engagement drop
        spike_engagement_drop=0.32,
        upload_interval_days=11,
        video_count=35,
        volatility_note="Occasional sharp view spikes with muted like/comment ratios; review engagement depth.",
    ),
    CreatorArchetype(
        channel_id="UC_DEMO_IN_TECH_07",
        name="DesiAudio & Gear",
        handle="@DesiAudioGear",
        niche="audio_wearables",
        language="English",
        city_region="Mumbai",
        subscribers=235_000,
        estimated_fee_inr=95_000,
        is_rising=False,
        audience_fit_tags=("audio", "tws", "smartwatches", "fitness"),
        base_views=74_000,
        trend_per_video=0.007,
        engagement_base=0.047,
        noise_sigma=0.15,
        sponsor_prob=0.16,
        spike_prob=0.03,
        spike_engagement_drop=0.90,
        upload_interval_days=15,
        video_count=32,
        volatility_note="Dependable mid-tier audio/wearable reviews; narrow audience outside audio launches.",
    ),
    CreatorArchetype(
        channel_id="UC_DEMO_IN_TECH_08",
        name="TamilTech Pulse",
        handle="@TamilTechPulse",
        niche="smartphones",
        language="Tamil",
        city_region="Chennai",
        subscribers=520_000,
        estimated_fee_inr=145_000,
        is_rising=False,
        audience_fit_tags=("smartphones", "regional_south", "budget_smartphones", "audio"),
        base_views=135_000,
        trend_per_video=0.014,
        engagement_base=0.052,
        noise_sigma=0.14,
        sponsor_prob=0.14,
        spike_prob=0.03,
        spike_engagement_drop=0.90,
        upload_interval_days=13,
        video_count=34,
        volatility_note="Loyal Tamil audience with low overlap against Hindi metro channels.",
    ),
    CreatorArchetype(
        channel_id="UC_DEMO_IN_TECH_09",
        name="TeluguCircuit",
        handle="@TeluguCircuit",
        niche="budget_gadgets",
        language="Telugu",
        city_region="Hyderabad",
        subscribers=142_000,
        estimated_fee_inr=60_000,
        is_rising=True,
        audience_fit_tags=("budget_smartphones", "regional_south", "laptops", "students"),
        base_views=46_000,
        trend_per_video=0.032,
        engagement_base=0.056,
        noise_sigma=0.16,
        sponsor_prob=0.11,
        spike_prob=0.04,
        spike_engagement_drop=0.88,
        upload_interval_days=13,
        video_count=33,
        volatility_note="Rising Telugu creator delivering efficient CPV in AP/Telangana markets.",
    ),
    CreatorArchetype(
        channel_id="UC_DEMO_IN_TECH_10",
        name="Vikram Silicon",
        handle="@VikramSilicon",
        niche="tech_explainers",
        language="English",
        city_region="Bengaluru",
        subscribers=640_000,
        estimated_fee_inr=195_000,
        is_rising=False,
        audience_fit_tags=("ai_tools", "chips", "developer", "flagship"),
        base_views=158_000,
        trend_per_video=0.010,
        engagement_base=0.054,
        noise_sigma=0.19,
        sponsor_prob=0.12,
        spike_prob=0.06,
        spike_engagement_drop=0.88,
        upload_interval_days=16,
        video_count=30,
        volatility_note="Deep explainer essays earn strong trust; release dates vary around major keynotes.",
    ),
    CreatorArchetype(
        channel_id="UC_DEMO_IN_TECH_11",
        name="Sana Laptop Guide",
        handle="@SanaLaptopGuide",
        niche="laptops_pc",
        language="Hinglish",
        city_region="Noida",
        subscribers=94_000,
        estimated_fee_inr=48_000,
        is_rising=True,
        audience_fit_tags=("laptops", "students", "developer", "productivity"),
        base_views=34_000,
        trend_per_video=0.034,
        engagement_base=0.061,
        noise_sigma=0.16,
        sponsor_prob=0.09,
        spike_prob=0.04,
        spike_engagement_drop=0.90,
        upload_interval_days=12,
        video_count=33,
        volatility_note="Rising student/coding laptop buyer guide; fewer subscribers than legacy channels.",
    ),
    CreatorArchetype(
        channel_id="UC_DEMO_IN_TECH_12",
        name="MetroTech Overload",
        handle="@MetroTechOverload",
        niche="budget_gadgets",
        language="Hindi",
        city_region="Gurugram",
        subscribers=1_620_000,
        estimated_fee_inr=330_000,
        is_rising=False,
        audience_fit_tags=("budget_smartphones", "accessories", "mass_market"),
        base_views=148_000,
        trend_per_video=-0.018,
        engagement_base=0.023,
        noise_sigma=0.25,
        sponsor_prob=0.38,
        spike_prob=0.08,
        spike_engagement_drop=0.55,
        upload_interval_days=12,
        video_count=34,
        volatility_note="Older hype-driven format cooling down; heavy ad integration dampens reach.",
    ),
    CreatorArchetype(
        channel_id="UC_DEMO_IN_TECH_13",
        name="Arjun Desk & Wear",
        handle="@ArjunDeskWear",
        niche="audio_wearables",
        language="Hinglish",
        city_region="Ahmedabad",
        subscribers=82_000,
        estimated_fee_inr=40_000,
        is_rising=True,
        audience_fit_tags=("audio", "tws", "productivity", "desk_setup"),
        base_views=29_000,
        trend_per_video=0.033,
        engagement_base=0.059,
        noise_sigma=0.17,
        sponsor_prob=0.10,
        spike_prob=0.04,
        spike_engagement_drop=0.88,
        upload_interval_days=13,
        video_count=32,
        volatility_note="Growing desk-setup & TWS niche audience; sensitive to price-tier mismatch.",
    ),
    CreatorArchetype(
        channel_id="UC_DEMO_IN_TECH_14",
        name="CodeCraft India",
        handle="@CodeCraftIndia",
        niche="ai_coding",
        language="English",
        city_region="Bengaluru",
        subscribers=310_000,
        estimated_fee_inr=130_000,
        is_rising=False,
        audience_fit_tags=("developer", "ai_tools", "laptops", "productivity"),
        base_views=92_000,
        trend_per_video=0.016,
        engagement_base=0.057,
        noise_sigma=0.15,
        sponsor_prob=0.13,
        spike_prob=0.04,
        spike_engagement_drop=0.92,
        upload_interval_days=14,
        video_count=32,
        volatility_note="High developer trust for SaaS, AI tooling, and workstation launches.",
    ),
    CreatorArchetype(
        channel_id="UC_DEMO_IN_TECH_15",
        name="CameraCheck Bharat",
        handle="@CameraCheckBharat",
        niche="smartphones",
        language="Hindi",
        city_region="Indore",
        subscribers=295_000,
        estimated_fee_inr=115_000,
        is_rising=False,
        audience_fit_tags=("smartphones", "camera_tests", "comparisons"),
        base_views=98_000,
        trend_per_video=0.012,
        engagement_base=0.048,
        noise_sigma=0.14,
        sponsor_prob=0.15,
        spike_prob=0.03,
        spike_engagement_drop=0.90,
        upload_interval_days=14,
        video_count=32,
        volatility_note="Reliable mid-tier smartphone camera comparisons with steady retention.",
    ),
    CreatorArchetype(
        channel_id="UC_DEMO_IN_TECH_16",
        name="Ananya Explains Tech",
        handle="@AnanyaExplains",
        niche="tech_explainers",
        language="Hinglish",
        city_region="Mumbai",
        subscribers=136_000,
        estimated_fee_inr=62_000,
        is_rising=True,
        audience_fit_tags=("ai_tools", "productivity", "smartphones", "students"),
        base_views=45_000,
        trend_per_video=0.029,
        engagement_base=0.055,
        noise_sigma=0.16,
        sponsor_prob=0.11,
        spike_prob=0.05,
        spike_engagement_drop=0.88,
        upload_interval_days=13,
        video_count=32,
        volatility_note="Strong explainer storytelling; performance dips if brief feels overly scripted.",
    ),
    CreatorArchetype(
        channel_id="UC_DEMO_IN_TECH_17",
        name="ViralDrop Unboxing",
        handle="@ViralDropUnboxing",
        niche="budget_gadgets",
        language="Hinglish",
        city_region="Surat",
        subscribers=1_120_000,
        estimated_fee_inr=265_000,
        is_rising=False,
        audience_fit_tags=("budget_smartphones", "giveaways", "unboxing"),
        base_views=96_000,
        trend_per_video=-0.014,
        engagement_base=0.014,
        noise_sigma=0.40,
        sponsor_prob=0.35,
        spike_prob=0.20,
        spike_engagement_drop=0.28,
        upload_interval_days=11,
        video_count=34,
        volatility_note="Large swing between giveaway spikes and regular uploads; low comment depth.",
    ),
    CreatorArchetype(
        channel_id="UC_DEMO_IN_TECH_18",
        name="Pranav PC Forge",
        handle="@PranavPCForge",
        niche="laptops_pc",
        language="Hindi",
        city_region="Chandigarh",
        subscribers=188_000,
        estimated_fee_inr=78_000,
        is_rising=False,
        audience_fit_tags=("pc_builds", "laptops", "gaming", "comparisons"),
        base_views=66_000,
        trend_per_video=0.015,
        engagement_base=0.050,
        noise_sigma=0.15,
        sponsor_prob=0.14,
        spike_prob=0.03,
        spike_engagement_drop=0.90,
        upload_interval_days=14,
        video_count=32,
        volatility_note="Loyal PC & gaming hardware buyers; lower relevance for audio-only accessories.",
    ),
)

TOPICS_BY_NICHE: dict[str, tuple[str, ...]] = {
    "smartphones": ("review", "comparison", "camera_test", "unboxing"),
    "laptops_pc": ("review", "benchmark", "comparison", "build_guide"),
    "ai_coding": ("tutorial", "tool_roundup", "benchmark", "deep_dive"),
    "budget_gadgets": ("roundup", "review", "unboxing", "comparison"),
    "audio_wearables": ("review", "comparison", "long_term_test", "roundup"),
    "tech_explainers": ("deep_dive", "news_analysis", "tool_roundup", "comparison"),
}

TOPIC_MULTIPLIERS: dict[str, float] = {
    "comparison": 1.18,
    "camera_test": 1.14,
    "roundup": 1.12,
    "benchmark": 1.08,
    "deep_dive": 1.10,
    "review": 1.02,
    "tutorial": 0.96,
    "tool_roundup": 1.07,
    "build_guide": 1.03,
    "long_term_test": 0.98,
    "news_analysis": 0.94,
    "unboxing": 0.89,
}


def _video_title(creator_name: str, niche: str, topic: str, idx: int) -> str:
    niche_label = niche.replace("_", " ").title()
    topic_label = topic.replace("_", " ").title()
    return f"{niche_label} {topic_label} #{idx + 1} — {creator_name} [Demo]"


def seed_demo_data(db_path: Path, reset: bool = False, seed: int = 42) -> dict[str, int]:
    """Populate SQLite with deterministic synthetic Indian tech YouTube creators and videos."""
    init_db(db_path)
    rng = np.random.default_rng(seed)

    with db_session(db_path) as conn:
        if reset:
            conn.execute("DELETE FROM creator_predictions;")
            conn.execute("DELETE FROM videos;")
            conn.execute("DELETE FROM creators;")
            conn.execute("DELETE FROM model_runs;")

        existing_count = conn.execute("SELECT COUNT(*) FROM creators;").fetchone()[0]
        if existing_count > 0 and not reset:
            video_count = conn.execute("SELECT COUNT(*) FROM videos;").fetchone()[0]
            return {"creators": int(existing_count), "videos": int(video_count), "seeded": 0}

        total_videos = 0
        for creator in CREATOR_ARCHETYPES:
            topics = TOPICS_BY_NICHE[creator.niche]
            video_rows: list[tuple[object, ...]] = []
            sponsored_count = 0

            start_dt = REFERENCE_NOW - timedelta(
                days=creator.upload_interval_days * creator.video_count
            )
            current_dt = start_dt

            for idx in range(creator.video_count):
                jitter_days = int(rng.integers(-2, 3))
                current_dt = current_dt + timedelta(
                    days=max(4, creator.upload_interval_days + jitter_days)
                )
                if current_dt >= REFERENCE_NOW:
                    current_dt = REFERENCE_NOW - timedelta(days=max(1, creator.video_count - idx))

                topic = topics[idx % len(topics)]
                is_sponsored = int(rng.random() < creator.sponsor_prob)
                sponsored_count += is_sponsored
                is_short = int(rng.random() < 0.08)

                # Festive season (Oct-Nov) boost in India
                season_mult = 1.16 if current_dt.month in (10, 11) else 1.0
                trend_mult = math.exp(creator.trend_per_video * idx)
                topic_mult = TOPIC_MULTIPLIERS.get(topic, 1.0)
                sponsor_mult = 0.84 if is_sponsored else 1.0
                short_mult = 0.78 if is_short else 1.0

                is_spike = rng.random() < creator.spike_prob
                spike_mult = float(rng.uniform(2.1, 3.6)) if is_spike else 1.0
                noise_mult = float(np.exp(rng.normal(0.0, creator.noise_sigma)))

                views_float = (
                    creator.base_views
                    * trend_mult
                    * topic_mult
                    * sponsor_mult
                    * short_mult
                    * season_mult
                    * spike_mult
                    * noise_mult
                )
                views = max(2_500, round(views_float))

                eng_rate = creator.engagement_base * float(rng.uniform(0.84, 1.18))
                if is_sponsored:
                    eng_rate *= 0.90
                if is_spike:
                    eng_rate *= creator.spike_engagement_drop

                likes = max(50, round(views * eng_rate * 0.88))
                comments = max(5, round(views * eng_rate * 0.12))
                duration_sec = (
                    int(rng.integers(35, 58)) if is_short else int(rng.integers(420, 1140))
                )

                video_rows.append(
                    (
                        f"vid_{creator.channel_id}_{idx + 1:03d}",
                        topic,
                        _video_title(creator.name, creator.niche, topic, idx),
                        current_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        duration_sec,
                        is_sponsored,
                        is_short,
                        views,
                        likes,
                        comments,
                        DEMO_DATA_LABEL,
                    )
                )

            saturation_ratio = round(sponsored_count / max(1, creator.video_count), 3)
            cursor = conn.execute(
                """
                INSERT INTO creators (
                    channel_id, name, handle, niche, language, city_region,
                    subscribers, estimated_fee_inr, fee_label, is_rising,
                    data_source, audience_fit_tags, sponsor_saturation_ratio,
                    volatility_note, fetched_at, terms_compliant
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    creator.channel_id,
                    creator.name,
                    creator.handle,
                    creator.niche,
                    creator.language,
                    creator.city_region,
                    creator.subscribers,
                    creator.estimated_fee_inr,
                    FEE_ESTIMATE_LABEL,
                    int(creator.is_rising),
                    DEMO_DATA_LABEL,
                    json.dumps(list(creator.audience_fit_tags)),
                    saturation_ratio,
                    creator.volatility_note,
                    REFERENCE_NOW.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    1,
                ),
            )
            creator_id = cursor.lastrowid
            for row in video_rows:
                conn.execute(
                    """
                    INSERT INTO videos (
                        video_id, creator_id, topic_category, title, published_at,
                        duration_sec, is_sponsored, is_short, views, likes, comments, data_source
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row[0],
                        creator_id,
                        row[1],
                        row[2],
                        row[3],
                        row[4],
                        row[5],
                        row[6],
                        row[7],
                        row[8],
                        row[9],
                        row[10],
                    ),
                )
            total_videos += len(video_rows)

    return {"creators": len(CREATOR_ARCHETYPES), "videos": total_videos, "seeded": 1}


def fetch_creators_with_videos(conn: sqlite3.Connection) -> list[dict]:
    """Return all creators paired with chronologically sorted videos."""
    creators = conn.execute("SELECT * FROM creators ORDER BY id ASC;").fetchall()
    results: list[dict] = []
    for row in creators:
        videos = conn.execute(
            "SELECT * FROM videos WHERE creator_id = ? ORDER BY published_at ASC;",
            (row["id"],),
        ).fetchall()
        item = dict(row)
        item["audience_fit_tags"] = json.loads(item["audience_fit_tags"])
        item["is_rising"] = bool(item["is_rising"])
        item["videos"] = [dict(v) for v in videos]
        results.append(item)
    return results
