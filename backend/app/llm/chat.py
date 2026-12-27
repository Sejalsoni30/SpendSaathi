"""Conversational Q&A, plan constraint edits, and ASCI disclosure guidance.

Strictly enforces SpendSaathi's rule: any optional LLM only interprets
conversational intent or polishes wording; all numbers, view ranges, fees,
diffs, and constraint outcomes come strictly from SQLite, LightGBM, and PuLP.
"""

from __future__ import annotations

import re
from typing import Any

from app.config import Settings
from app.llm.interpreter import format_inr, parse_inr_amount

ASCI_DISCLOSURE_REMINDER: dict[str, Any] = {
    "authority": "Advertising Standards Council of India (ASCI)",
    "applies_when": (
        "Mandatory whenever a material connection exists (paid sponsorship, free review unit, "
        "barter, or affiliate commission). Both brand and creator share compliance responsibility."
    ),
    "approved_labels": ["#Ad", "#Advertisement", "#Sponsored", "#Collaboration", "#Partnership"],
    "youtube_checklist": [
        "State paid partnership/sponsorship verbally within the first 10 seconds of the video.",
        "Show an approved on-screen text disclosure overlay (for >=1/3 of runtime on 15s-2m videos, or throughout the sponsored segment on >2m videos).",
        "Place the approved disclosure label in the first two lines of the YouTube description (visible before 'Show More').",
        "Enable YouTube Studio's 'Paid promotion' disclosure checkbox prior to publishing.",
    ],
}


def _match_creator_in_message(
    msg_lower: str,
    creators: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Match a creator mentioned by full name, handle, or distinctive token."""
    best: tuple[int, dict[str, Any]] | None = None
    for c in creators:
        name_lower = c["name"].lower()
        handle_lower = c["handle"].lower().lstrip("@")
        if name_lower in msg_lower or handle_lower in msg_lower:
            return c
        tokens = [t for t in re.split(r"[^a-z0-9]+", name_lower) if len(t) >= 4]
        # Avoid generic tech words that match too broadly
        generic = {"tech", "hindi", "india", "gadgets", "guide", "labs", "rising", "budget"}
        distinctive = [t for t in tokens if t not in generic]
        hits = sum(1 for t in distinctive if re.search(rf"\b{re.escape(t)}\b", msg_lower))
        if hits > 0 and (best is None or hits > best[0]):
            best = (hits, c)
    return best[1] if best else None


def interpret_chat_command(
    message: str,
    plan_record: dict[str, Any],
    all_creators: list[dict[str, Any]],
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Classify user message into either a factual Q&A reply or a PuLP mutation request."""
    _ = settings  # Keyless deterministic command routing ensures zero hallucinated edits
    msg = message.strip()
    msg_lower = msg.lower()
    plan = plan_record["plan"]
    matched_creator = _match_creator_in_message(msg_lower, all_creators)

    # 1. "Why not <creator>?" or creator explanation queries
    if (
        "why not" in msg_lower
        or "why was" in msg_lower
        or "why is" in msg_lower
        or "excluded" in msg_lower
        or "skipped" in msg_lower
        or (matched_creator and not any(v in msg_lower for v in ("lock", "add", "include", "remove", "drop", "exclude", "restore", "unlock")))
    ):
        if matched_creator:
            cid = int(matched_creator["id"])
            selected_match = next(
                (c for c in plan["selected_creators"] if int(c["id"]) == cid), None
            )
            if selected_match:
                why_text = " ".join(selected_match["why_factors"][:2])
                return {
                    "kind": "answer",
                    "reply": (
                        f"{selected_match['name']} IS already backed in this plan at "
                        f"{format_inr(selected_match['allocated_inr'])} (fee estimate). "
                        f"Forecast: {selected_match['predicted_low_views']:,} low / "
                        f"{selected_match['predicted_likely_views']:,} likely / "
                        f"{selected_match['predicted_high_views']:,} high views "
                        f"(₹{selected_match['cpv_likely_inr']:.2f}/view). {why_text}"
                    ),
                }
            excluded_match = next(
                (c for c in plan["excluded_creators"] if int(c["creator_id"]) == cid), None
            )
            if excluded_match:
                reasons = " ".join(excluded_match["reasons"])
                return {
                    "kind": "answer",
                    "reply": (
                        f"Why not {excluded_match['name']} ({excluded_match['subscribers']:,} subs, "
                        f"{format_inr(excluded_match['estimated_fee_inr'])} fee estimate): "
                        f"{reasons} Forecast: {excluded_match['predicted_likely_views']:,} likely views "
                        f"(₹{excluded_match['cpv_likely_inr']:.2f}/view). "
                        f"{excluded_match['swap_tradeoff_note']}"
                    ),
                }

        top_skipped = plan["excluded_creators"][:3]
        summary_lines = "; ".join(
            f"{c['name']} ({format_inr(c['estimated_fee_inr'])} est.): {c['reasons'][0]}"
            for c in top_skipped
        )
        return {
            "kind": "answer",
            "reply": (
                f"Top unselected creators and their primary optimiser reasons: {summary_lines}. "
                "Ask about a specific creator by name (e.g. 'Why not Aarav Gadgets Hindi?') for full swap trade-offs."
            ),
        }

    # 2. Plan trade-offs / risks / ASCI questions
    if any(k in msg_lower for k in ("given up", "tradeoff", "trade-off", "opportunity")):
        return {
            "kind": "answer",
            "reply": "What was given up in this allocation: " + " | ".join(plan["tradeoffs"]),
        }

    if any(k in msg_lower for k in ("wrong", "risk", "fail", "downside")):
        return {
            "kind": "answer",
            "reply": "What could prove this plan wrong: " + " | ".join(plan["risks_to_plan"]),
        }

    if any(k in msg_lower for k in ("asci", "disclosure", "sponsor label", "compliance")):
        return {
            "kind": "answer",
            "reply": (
                f"{ASCI_DISCLOSURE_REMINDER['authority']} rules: "
                f"{ASCI_DISCLOSURE_REMINDER['applies_when']} Key YouTube steps: "
                + " ".join(ASCI_DISCLOSURE_REMINDER["youtube_checklist"])
            ),
        }

    # 3. Budget edits (e.g., "Cut the budget to ₹6,00,000")
    new_budget = parse_inr_amount(msg)
    if new_budget is not None and any(
        w in msg_lower for w in ("budget", "cut", "reduce", "increase", "raise", "set", "change", "to", "₹", "lakh", "crore")
    ):
        return {
            "kind": "mutation",
            "patch": {"budget_inr": new_budget, "instruction": msg},
        }

    # 4. Constraint percentage edits (reserve, rising share, creator cap)
    pct_match = re.search(r"(\d{1,2})\s*%", msg_lower)
    if pct_match:
        pct_val = int(pct_match.group(1)) / 100.0
        if "reserve" in msg_lower:
            return {
                "kind": "mutation",
                "patch": {"reserve_pct": min(0.60, max(0.0, pct_val)), "instruction": msg},
            }
        if "rising" in msg_lower or "emerging" in msg_lower:
            return {
                "kind": "mutation",
                "patch": {"min_rising_share_pct": min(0.85, max(0.0, pct_val)), "instruction": msg},
            }
        if "cap" in msg_lower:
            return {
                "kind": "mutation",
                "patch": {"max_creator_share_pct": min(1.0, max(0.15, pct_val)), "instruction": msg},
            }

    # 5. Lock / unlock / remove / restore creator
    if matched_creator:
        cid = int(matched_creator["id"])
        if any(w in msg_lower for w in ("remove", "drop", "exclude", "ban", "skip")):
            return {
                "kind": "mutation",
                "patch": {"remove_creator_id": cid, "instruction": msg},
            }
        if any(w in msg_lower for w in ("unlock", "unpin")):
            return {
                "kind": "mutation",
                "patch": {"unlock_creator_id": cid, "instruction": msg},
            }
        if any(w in msg_lower for w in ("restore", "unban")):
            return {
                "kind": "mutation",
                "patch": {"restore_creator_id": cid, "instruction": msg},
            }
        if any(w in msg_lower for w in ("lock", "pin", "add", "include", "keep", "back")):
            return {
                "kind": "mutation",
                "patch": {"lock_creator_id": cid, "instruction": msg},
            }

    # 6. Fallback helpful guidance without inventing numbers
    return {
        "kind": "answer",
        "reply": (
            f"Current plan backs {len(plan['selected_creators'])} creators at "
            f"{format_inr(plan['allocated_spend_inr'])} (plus {format_inr(plan['reserve_inr'])} reserve) "
            f"for {plan['total_predicted_likely_views']:,} likely views. "
            "Try asking: 'Why not Aarav Gadgets Hindi?', 'Cut the budget to ₹6,00,000', "
            "'Lock KiranByte Rising', 'Remove PixelBazaar Labs', or 'Set rising share to 35%'."
        ),
    }
