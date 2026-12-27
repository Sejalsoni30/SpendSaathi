"""Backend-only goal reading and narrative explanation for SpendSaathi.

Design rule: The LLM only interprets user intent and explains results.
All numerical estimates, predictions, and allocations come exclusively
from SQLite data, the LightGBM model, and the PuLP optimiser.
When ``LLM_API_KEY`` is unset (demo mode), deterministic parsing and
template explanations handle everything cleanly without external keys.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from typing import Any

import httpx

from app.config import Settings

DEFAULT_BUDGET_INR = 1_000_000

NICHE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "smartphones": ("smartphone", "phone", "mobile", "5g", "camera", "flagship", "android"),
    "laptops_pc": ("laptop", "pc", "desktop", "workstation", "gaming", "gpu", "macbook"),
    "ai_coding": ("ai", "coding", "developer", "dev", "saas", "software", "programming", "llm"),
    "budget_gadgets": ("budget", "affordable", "value", "student", "students", "under 20", "under 25", "accessories"),
    "audio_wearables": ("audio", "earbuds", "tws", "headphone", "headphones", "smartwatch", "wearable", "watch"),
    "tech_explainers": ("explainer", "chip", "semiconductor", "launch", "awareness", "general tech"),
}

LANGUAGE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Hindi": ("hindi",),
    "Hinglish": ("hinglish",),
    "English": ("english",),
    "Tamil": ("tamil", "chennai", "tamilnadu"),
    "Telugu": ("telugu", "hyderabad", "andhra", "telangana"),
}

TAG_KEYWORDS: dict[str, tuple[str, ...]] = {
    "students": ("student", "students", "college", "campus"),
    "developer": ("developer", "developers", "coding", "coder", "engineer", "ai"),
    "flagship": ("flagship", "premium", "pro", "ultra"),
    "camera_tests": ("camera", "photo", "video", "portrait"),
    "budget_smartphones": ("budget", "affordable", "under 20k", "under 25k", "value"),
    "regional_south": ("south", "tamil", "telugu", "chennai"),
    "audio": ("audio", "tws", "earbuds", "sound", "anc"),
    "ai_tools": ("ai", "tool", "tools", "automation", "productivity"),
    "gaming": ("gaming", "gamer", "fps", "esports"),
}


@dataclass(frozen=True)
class ParsedGoal:
    goal_text: str
    budget_inr: int
    target_niches: tuple[str, ...]
    target_languages: tuple[str, ...]
    target_tags: tuple[str, ...]
    reserve_pct: float
    max_creator_share_pct: float
    min_rising_share_pct: float
    risk_aversion: float
    parser_mode: str
    interpretation_notes: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def parse_inr_amount(text: str) -> int | None:
    """Extract Indian Rupee budget from formats like ₹10,00,000, 10 lakh, 1.5 cr, 6L."""
    cleaned = text.lower().replace(",", "").replace("₹", " ").replace("rs.", " ").replace("rs", " ")

    # Crore / cr
    cr_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:crore|crores|cr)\b", cleaned)
    if cr_match:
        return max(10_000, round(float(cr_match.group(1)) * 10_000_000))

    # Lakh / lac / L
    lakh_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakhs|lakh|lacs|lac|l)\b", cleaned)
    if lakh_match:
        return max(10_000, round(float(lakh_match.group(1)) * 100_000))

    # Thousand / k
    k_match = re.search(r"(\d+(?:\.\d+)?)\s*k\b", cleaned)
    if k_match:
        val = float(k_match.group(1)) * 1_000
        if val >= 20_000:
            return round(val)

    # Plain large number >= 25,000 (avoid grabbing "under 20" or "10 videos")
    for num_match in re.finditer(r"\b(\d{5,9})\b", cleaned):
        candidate = int(num_match.group(1))
        if candidate >= 25_000:
            return candidate

    return None


def _match_keywords(text_lower: str, mapping: dict[str, tuple[str, ...]]) -> tuple[str, ...]:
    matched: list[str] = []
    for key, keywords in mapping.items():
        if any(re.search(rf"\b{re.escape(kw)}\b", text_lower) for kw in keywords):
            matched.append(key)
    return tuple(matched)


def parse_goal_deterministic(goal_text: str) -> ParsedGoal:
    """Parse natural-language goal & INR budget deterministically without any LLM key."""
    text = goal_text.strip()
    text_lower = text.lower()
    notes: list[str] = []

    budget = parse_inr_amount(text)
    if budget is None:
        budget = DEFAULT_BUDGET_INR
        notes.append("No explicit budget found in prompt; defaulted to ₹10,00,000.")

    niches = _match_keywords(text_lower, NICHE_KEYWORDS)
    languages = _match_keywords(text_lower, LANGUAGE_KEYWORDS)
    tags = _match_keywords(text_lower, TAG_KEYWORDS)

    reserve_pct = 0.10
    res_match = re.search(r"(\d{1,2})\s*%?\s*reserve", text_lower)
    if res_match:
        reserve_pct = min(0.40, max(0.0, int(res_match.group(1)) / 100.0))

    rising_pct = 0.25
    ris_match = re.search(r"(\d{1,2})\s*%?\s*(?:rising|emerging)", text_lower)
    if ris_match:
        rising_pct = min(0.80, max(0.0, int(ris_match.group(1)) / 100.0))

    cap_pct = 0.35
    cap_match = re.search(r"(?:cap|max(?:imum)?)\s*(?:of)?\s*(\d{1,2})\s*%", text_lower)
    if cap_match:
        cap_pct = min(0.80, max(0.15, int(cap_match.group(1)) / 100.0))

    risk_aversion = 0.45
    if any(w in text_lower for w in ("safe", "conservative", "low risk", "steady", "consistent")):
        risk_aversion = 0.65
        notes.append("Applied conservative risk posture (stronger penalty on volatile spikes).")
    elif any(w in text_lower for w in ("aggressive", "experimental", "max reach", "high upside")):
        risk_aversion = 0.25
        notes.append("Applied growth-tilted risk posture.")

    if not niches:
        notes.append("Broad Indian tech YouTube scope across niches.")

    return ParsedGoal(
        goal_text=text,
        budget_inr=budget,
        target_niches=niches,
        target_languages=languages,
        target_tags=tags,
        reserve_pct=reserve_pct,
        max_creator_share_pct=cap_pct,
        min_rising_share_pct=rising_pct,
        risk_aversion=risk_aversion,
        parser_mode="deterministic_demo",
        interpretation_notes=tuple(notes),
    )


def _optional_llm_intent_refine(
    goal_text: str,
    base: ParsedGoal,
    settings: Settings,
) -> ParsedGoal:
    """Use backend-only LLM strictly to refine qualitative tags/niches when key exists.

    Never accepts unvalidated numbers; budget and percentages remain bounded by
    deterministic parsing unless explicitly corroborated.
    """
    if not settings.has_llm_key:
        return base

    prompt = (
        "Extract campaign intent JSON from this Indian tech YouTube sponsorship brief. "
        "Allowed niches: smartphones, laptops_pc, ai_coding, budget_gadgets, audio_wearables, tech_explainers. "
        "Allowed languages: Hindi, Hinglish, English, Tamil, Telugu. "
        "Return JSON with keys: target_niches (list), target_languages (list), summary_note (string). "
        f"Brief: {goal_text}"
    )
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(
                f"{settings.llm_base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                json={
                    "model": settings.llm_model,
                    "temperature": 0.0,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": "Return compact valid JSON only."},
                        {"role": "user", "content": prompt},
                    ],
                },
            )
            resp.raise_for_status()
            raw = resp.json()["choices"][0]["message"]["content"]
            parsed = json.loads(raw)

        valid_niches = tuple(n for n in parsed.get("target_niches", []) if n in NICHE_KEYWORDS)
        valid_langs = tuple(l for l in parsed.get("target_languages", []) if l in LANGUAGE_KEYWORDS)
        note = str(parsed.get("summary_note", "")).strip()
        notes = list(base.interpretation_notes)
        if note:
            notes.append(note[:160])

        return ParsedGoal(
            goal_text=base.goal_text,
            budget_inr=base.budget_inr,
            target_niches=valid_niches or base.target_niches,
            target_languages=valid_langs or base.target_languages,
            target_tags=base.target_tags,
            reserve_pct=base.reserve_pct,
            max_creator_share_pct=base.max_creator_share_pct,
            min_rising_share_pct=base.min_rising_share_pct,
            risk_aversion=base.risk_aversion,
            parser_mode="llm_assisted",
            interpretation_notes=tuple(notes),
        )
    except (httpx.HTTPError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        return base


def interpret_goal(goal_text: str, settings: Settings | None = None) -> ParsedGoal:
    """Interpret user goal text using deterministic parser + optional backend LLM refinement."""
    base = parse_goal_deterministic(goal_text)
    if settings is not None and settings.has_llm_key:
        return _optional_llm_intent_refine(goal_text, base, settings)
    return base


def format_inr(amount: float) -> str:
    """Format integer/float in Indian numbering system (e.g. ₹10,00,000)."""
    neg = amount < 0
    num = round(abs(amount))
    s = str(num)
    if len(s) <= 3:
        formatted = s
    else:
        last3 = s[-3:]
        rest = s[:-3]
        parts: list[str] = []
        while len(rest) > 2:
            parts.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            parts.append(rest)
        formatted = ",".join(reversed(parts)) + "," + last3
    return f"-₹{formatted}" if neg else f"₹{formatted}"


def build_plan_narrative(plan: dict[str, Any], parsed_goal: dict[str, Any]) -> str:
    """Generate a factual, number-grounded explanation solely from model & optimiser outputs."""
    selected = plan["selected_creators"]
    rising_count = sum(1 for c in selected if c["is_rising"])
    top_names = ", ".join(c["name"] for c in selected[:3])
    return (
        f"Allocated {format_inr(plan['allocated_spend_inr'])} across {len(selected)} Indian tech "
        f"YouTube creators (including {rising_count} rising creator(s), representing "
        f"{round(plan['actual_rising_share_pct'] * 100, 1)}% of spend) while holding "
        f"{format_inr(plan['reserve_inr'])} in reserve within your {format_inr(plan['budget_inr'])} "
        f"budget. Lead picks: {top_names or 'none'}. Expected sponsored reach is "
        f"{plan['total_predicted_low_views']:,} (low) to {plan['total_predicted_likely_views']:,} "
        f"(likely) to {plan['total_predicted_high_views']:,} (high) views at an estimated blended CPV of "
        f"₹{plan['blended_cpv_inr']:.2f}/view. All figures reflect Demo data and fee estimates, "
        f"computed by the LightGBM quantile model and PuLP optimiser ({parsed_goal['parser_mode']})."
    )
