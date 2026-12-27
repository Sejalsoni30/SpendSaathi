"""PuLP MILP budget optimiser for SpendSaathi creator sponsorship allocation."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pulp

from app.data.database import db_session
from app.ml.predictor import ensure_model_ready


class OptimisationError(ValueError):
    """Raised when optimiser inputs or constraints are infeasible."""


@dataclass(frozen=True)
class OptimisationConstraints:
    """Explicit constraints controlling the PuLP allocation."""

    budget_inr: int
    reserve_pct: float = 0.10
    max_creator_share_pct: float = 0.35
    min_rising_share_pct: float = 0.25
    locked_creator_ids: tuple[int, ...] = ()
    removed_creator_ids: tuple[int, ...] = ()
    target_niches: tuple[str, ...] = ()
    target_languages: tuple[str, ...] = ()
    target_tags: tuple[str, ...] = ()
    risk_aversion: float = 0.45
    notes: list[str] = field(default_factory=list)


def load_creator_candidates(db_path: Path) -> list[dict[str, Any]]:
    """Ensure model predictions exist and load all creator rows with latest predictions."""
    ensure_model_ready(db_path)
    with db_session(db_path) as conn:
        return _fetch_candidates_from_conn(conn)


def _fetch_candidates_from_conn(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    run_row = conn.execute(
        "SELECT run_id FROM model_runs ORDER BY id DESC LIMIT 1;"
    ).fetchone()
    if not run_row:
        raise OptimisationError("No trained model run found in database.")
    run_id = run_row["run_id"]

    rows = conn.execute(
        """
        SELECT
            c.*,
            p.predicted_low_views,
            p.predicted_likely_views,
            p.predicted_high_views,
            p.predicted_engagement_rate,
            p.baseline_median_10_views,
            p.cpv_likely_inr,
            p.risk_score,
            p.risk_flags_json,
            p.why_factors_json
        FROM creators c
        JOIN creator_predictions p ON p.creator_id = c.id
        WHERE p.run_id = ?
        ORDER BY c.id ASC;
        """,
        (run_id,),
    ).fetchall()

    candidates: list[dict[str, Any]] = []
    for r in rows:
        item = dict(r)
        item["is_rising"] = bool(item["is_rising"])
        item["audience_fit_tags"] = json.loads(item["audience_fit_tags"])
        item["risk_flags"] = json.loads(item["risk_flags_json"])
        item["why_factors"] = json.loads(item["why_factors_json"])
        item["run_id"] = run_id
        candidates.append(item)
    return candidates


def _goal_fit_score(creator: dict[str, Any], constraints: OptimisationConstraints) -> tuple[float, list[str]]:
    """Compute goal alignment multiplier purely from deterministic tags, niche, and language."""
    reasons: list[str] = []
    mult = 1.0

    if constraints.target_niches:
        if creator["niche"] in constraints.target_niches:
            mult += 0.28
            reasons.append(f"Direct niche match ({creator['niche'].replace('_', ' ')}).")
        else:
            mult -= 0.08
    if constraints.target_languages:
        if creator["language"] in constraints.target_languages:
            mult += 0.16
            reasons.append(f"Target language match ({creator['language']}).")
        else:
            mult -= 0.05

    if constraints.target_tags:
        overlap = set(creator["audience_fit_tags"]).intersection(set(constraints.target_tags))
        if overlap:
            mult += min(0.20, 0.08 * len(overlap))
            reasons.append(f"Audience tags aligned: {', '.join(sorted(overlap))}.")

    return max(0.65, round(mult, 4)), reasons


def _creator_utility(creator: dict[str, Any], constraints: OptimisationConstraints) -> tuple[float, float, list[str]]:
    """Risk-adjusted expected performance utility for PuLP objective."""
    fit_mult, fit_reasons = _goal_fit_score(creator, constraints)
    likely = float(creator["predicted_likely_views"])
    low = float(creator["predicted_low_views"])
    expected_engagements = likely * float(creator["predicted_engagement_rate"])
    risk_discount = max(0.35, 1.0 - constraints.risk_aversion * float(creator["risk_score"]))

    base_perf = (0.72 * likely) + (0.28 * low) + (5.0 * expected_engagements)
    utility = base_perf * fit_mult * risk_discount
    return round(utility, 2), fit_mult, fit_reasons


def _validate_constraints(
    candidates: list[dict[str, Any]],
    constraints: OptimisationConstraints,
) -> tuple[int, int, int]:
    if constraints.budget_inr <= 0:
        raise OptimisationError("Budget must be strictly positive (in INR).")
    if not (0.0 <= constraints.reserve_pct < 1.0):
        raise OptimisationError("reserve_pct must be between 0.0 and < 1.0.")
    if not (0.0 < constraints.max_creator_share_pct <= 1.0):
        raise OptimisationError("max_creator_share_pct must be in (0.0, 1.0].")
    if not (0.0 <= constraints.min_rising_share_pct <= 1.0):
        raise OptimisationError("min_rising_share_pct must be in [0.0, 1.0].")

    overlap = set(constraints.locked_creator_ids).intersection(constraints.removed_creator_ids)
    if overlap:
        raise OptimisationError(
            f"Creators cannot be both locked and removed: {sorted(overlap)}"
        )

    reserve_inr = round(constraints.budget_inr * constraints.reserve_pct)
    investable_inr = constraints.budget_inr - reserve_inr
    creator_cap_inr = round(constraints.budget_inr * constraints.max_creator_share_pct)

    by_id = {c["id"]: c for c in candidates}
    locked_total = 0
    for cid in constraints.locked_creator_ids:
        if cid not in by_id:
            raise OptimisationError(f"Locked creator id {cid} was not found.")
        c = by_id[cid]
        fee = int(c["estimated_fee_inr"])
        if fee > creator_cap_inr:
            raise OptimisationError(
                f"Locked creator {c['name']} (estimated fee ₹{fee:,}) exceeds "
                f"single-creator cap ₹{creator_cap_inr:,} ({round(constraints.max_creator_share_pct * 100)}% of budget)."
            )
        locked_total += round(fee * 0.60 / 1000) * 1000

    if locked_total > investable_inr:
        raise OptimisationError(
            f"Locked creator minimum fees (₹{locked_total:,}) exceed investable budget "
            f"₹{investable_inr:,} after ₹{reserve_inr:,} reserve."
        )

    return reserve_inr, investable_inr, creator_cap_inr


def _build_creator_checkpoint(creator: dict[str, Any]) -> dict[str, Any]:
    """Build a concrete pre-booking & early-signal checkpoint for one backed creator."""
    min_views = int(creator["predicted_low_views"])
    likely_views = int(creator["predicted_likely_views"])
    min_eng_pct = round(float(creator["predicted_engagement_rate"]) * 0.70 * 100, 2)
    is_reduced = creator.get("allocation_tier") == "integration_reduced"

    if creator["risk_flags"]:
        risk_level = "elevated"
        title = "Verify engagement authenticity & sponsor spacing"
        pre_check = (
            f"{creator['risk_flags'][0]} Inspect comments on last 3 uploads before deposit."
        )
    elif creator["is_rising"]:
        risk_level = "moderate"
        title = "Confirm sustained rising momentum"
        pre_check = (
            "Verify recent view growth spans >=3 topics rather than a single viral upload, "
            "and lock clear deliverable timing."
        )
    elif is_reduced:
        risk_level = "moderate"
        title = "Confirm 60s integration placement & hook"
        pre_check = (
            "Reduced from full dedicated video to 60s integration (60% fee estimate); "
            "ensure integration sits in the first 3 minutes."
        )
    else:
        risk_level = "standard"
        title = "Confirm topic fit & sponsored retention"
        pre_check = (
            f"Match deliverable angle to creator's top-performing format ({creator['niche'].replace('_', ' ')}) "
            f"and avoid heavy back-to-back sponsor weeks."
        )

    return {
        "creator_id": int(creator["id"]),
        "creator_name": creator["name"],
        "format_tier": creator.get("allocation_tier", "dedicated"),
        "risk_level": risk_level,
        "checkpoint_title": title,
        "pre_booking_check": pre_check,
        "early_signal_to_watch": (
            f"Plan assumption weakens if 7-day views fall below P10 floor ({min_views:,} views vs. "
            f"{likely_views:,} likely) or engagement drops below {min_eng_pct:.2f}%."
        ),
    }


def optimise_budget(
    candidates: list[dict[str, Any]],
    constraints: OptimisationConstraints,
) -> dict[str, Any]:
    """Solve creator selection & spend allocation (Dedicated vs Reduced Integration) using PuLP."""
    reserve_inr, investable_inr, creator_cap_inr = _validate_constraints(candidates, constraints)

    prob = pulp.LpProblem("SpendSaathi_Creator_Allocation", pulp.LpMaximize)

    z_full: dict[int, pulp.LpVariable] = {}
    z_lite: dict[int, pulp.LpVariable] = {}
    full_fees: dict[int, int] = {}
    lite_fees: dict[int, int] = {}
    utilities: dict[int, float] = {}
    fit_info: dict[int, tuple[float, list[str]]] = {}

    for c in candidates:
        cid = int(c["id"])
        fee = int(c["estimated_fee_inr"])
        full_fees[cid] = fee
        lite_fees[cid] = max(10_000, round(fee * 0.60 / 1000) * 1000)
        z_full[cid] = prob.add_variable(f"full_{cid}", cat=pulp.LpBinary)
        z_lite[cid] = prob.add_variable(f"lite_{cid}", cat=pulp.LpBinary)
        prob += z_full[cid] + z_lite[cid] <= 1, f"SingleFormat_{cid}"
        util, fit_mult, fit_reasons = _creator_utility(c, constraints)
        utilities[cid] = util
        fit_info[cid] = (fit_mult, fit_reasons)

    # Objective: Dedicated (1.0x utility) preferred over Reduced 60s Integration (0.57x utility for 0.60x fee)
    # so budget cuts gracefully downgrade some creators to Integration while preserving reach.
    prob += pulp.lpSum(
        utilities[c["id"]] * (z_full[c["id"]] + 0.57 * z_lite[c["id"]])
        for c in candidates
    )

    # 1. Total spend + reserve <= budget (equivalently total spend <= investable_inr)
    total_spend_expr = pulp.lpSum(
        full_fees[c["id"]] * z_full[c["id"]] + lite_fees[c["id"]] * z_lite[c["id"]]
        for c in candidates
    )
    prob += total_spend_expr <= investable_inr, "Budget_Minus_Reserve_Cap"

    # 2. Single-creator cap & lock/remove constraints
    removed_set = set(constraints.removed_creator_ids)
    locked_set = set(constraints.locked_creator_ids)
    for c in candidates:
        cid = int(c["id"])
        fee = full_fees[cid]
        if cid in removed_set or fee > creator_cap_inr:
            prob += z_full[cid] == 0, f"IneligibleFull_{cid}"
            prob += z_lite[cid] == 0, f"IneligibleLite_{cid}"
        if cid in locked_set:
            prob += z_full[cid] + z_lite[cid] == 1, f"Locked_{cid}"

    # 3. Rising-creator share constraint: sum(rising spend) >= min_rising_share * sum(all spend)
    r = constraints.min_rising_share_pct
    if r > 0.0:
        rising_lhs = pulp.lpSum(
            ((1.0 - r) if c["is_rising"] else (-r))
            * (full_fees[c["id"]] * z_full[c["id"]] + lite_fees[c["id"]] * z_lite[c["id"]])
            for c in candidates
        )
        prob += rising_lhs >= 0, "Rising_Creator_Minimum_Share"

    status_code = prob.solve(pulp.PULP_CBC_CMD(msg=False))
    status_name = pulp.LpStatus[status_code]
    if status_name != "Optimal":
        raise OptimisationError(
            f"No feasible creator allocation satisfies all constraints (solver status: {status_name}). "
            "Try reducing locked creators, increasing budget, or lowering the rising-creator share."
        )

    selected: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    for c in candidates:
        cid = int(c["id"])
        picked_full = round(float(pulp.value(z_full[cid]) or 0.0)) == 1
        picked_lite = round(float(pulp.value(z_lite[cid]) or 0.0)) == 1
        chosen = picked_full or picked_lite
        tier = "dedicated" if picked_full else ("integration_reduced" if picked_lite else "none")
        alloc = full_fees[cid] if picked_full else (lite_fees[cid] if picked_lite else 0)
        view_scale = 1.0 if picked_full else (0.58 if picked_lite else 1.0)

        low_v = round(int(c["predicted_low_views"]) * view_scale)
        likely_v = round(int(c["predicted_likely_views"]) * view_scale)
        high_v = round(int(c["predicted_high_views"]) * view_scale)
        fit_mult, fit_reasons = fit_info[cid]
        enriched = {
            **c,
            "utility_score": utilities[cid],
            "goal_fit_multiplier": fit_mult,
            "goal_fit_reasons": fit_reasons,
            "is_locked": cid in locked_set,
            "is_removed": cid in removed_set,
            "allocation_tier": tier,
            "allocation_label": (
                "Dedicated video"
                if picked_full
                else ("60s Integration (reduced)" if picked_lite else "Unselected")
            ),
            "allocated_inr": alloc,
            "predicted_low_views": low_v,
            "predicted_likely_views": likely_v,
            "predicted_high_views": high_v,
            "cpv_likely_inr": round(alloc / max(1, likely_v), 2) if chosen else c["cpv_likely_inr"],
            "expected_engagements": round(likely_v * c["predicted_engagement_rate"]),
        }
        if chosen:
            selected.append(enriched)
        else:
            excluded.append(enriched)

    selected.sort(key=lambda item: item["allocated_inr"], reverse=True)

    allocated_spend = sum(item["allocated_inr"] for item in selected)
    rising_spend = sum(item["allocated_inr"] for item in selected if item["is_rising"])
    rising_share = round(rising_spend / allocated_spend, 4) if allocated_spend > 0 else 0.0
    unallocated_inr = investable_inr - allocated_spend

    # Hard safety check on financial invariants
    assert allocated_spend + reserve_inr <= constraints.budget_inr

    total_low_views = sum(item["predicted_low_views"] for item in selected)
    total_likely_views = sum(item["predicted_likely_views"] for item in selected)
    total_high_views = sum(item["predicted_high_views"] for item in selected)
    total_expected_engagements = sum(item["expected_engagements"] for item in selected)
    blended_cpv = round(allocated_spend / max(1, total_likely_views), 2) if allocated_spend > 0 else 0.0

    # Build quantitative "Why not this creator?" diagnostics for every excluded creator
    avg_selected_cpv = blended_cpv if blended_cpv > 0 else 999.0
    excluded_reasons: list[dict[str, Any]] = []
    for item in excluded:
        cid = item["id"]
        fee = int(item["estimated_fee_inr"])
        reasons: list[str] = []
        if cid in removed_set:
            reasons.append("Excluded by your remove constraint.")
        if fee > creator_cap_inr:
            reasons.append(
                f"Estimated fee ₹{fee:,} exceeds the {round(constraints.max_creator_share_pct * 100)}% "
                f"single-creator cap (₹{creator_cap_inr:,})."
            )
        elif fee > investable_inr:
            reasons.append(
                f"Estimated fee ₹{fee:,} exceeds the investable budget ₹{investable_inr:,}."
            )
        if item["cpv_likely_inr"] > avg_selected_cpv * 1.15:
            reasons.append(
                f"Higher cost per expected view (₹{item['cpv_likely_inr']:.2f}/view vs. "
                f"plan blend ₹{avg_selected_cpv:.2f}/view)."
            )
        if item["risk_flags"]:
            reasons.extend(item["risk_flags"][:1])
        if not reasons:
            reasons.append(
                "Outranked on risk-adjusted views per rupee or displaced by the rising-creator share floor."
            )

        # Counterfactual note: how much budget / swap this creator would displace
        displaced_names = []
        running_fee = 0
        for s in sorted(selected, key=lambda row: row["utility_score"] / max(1, row["allocated_inr"])):
            if running_fee >= fee:
                break
            if not s["is_locked"]:
                displaced_names.append(s["name"])
                running_fee += s["allocated_inr"]

        excluded_reasons.append(
            {
                "creator_id": cid,
                "name": item["name"],
                "handle": item["handle"],
                "subscribers": item["subscribers"],
                "estimated_fee_inr": fee,
                "fee_label": item["fee_label"],
                "is_rising": item["is_rising"],
                "predicted_likely_views": item["predicted_likely_views"],
                "cpv_likely_inr": item["cpv_likely_inr"],
                "risk_score": item["risk_score"],
                "reasons": reasons,
                "swap_tradeoff_note": (
                    f"Adding {item['name']} (₹{fee:,} estimate) would require dropping or displacing "
                    f"~₹{fee:,} of backed creators ({', '.join(displaced_names) if displaced_names else 'budget or cap constraints'})."
                ),
            }
        )

    # What was given up (explicit opportunity costs & trade-offs)
    high_sub_skipped = sorted(
        [e for e in excluded_reasons if not e["is_rising"]],
        key=lambda e: e["subscribers"],
        reverse=True,
    )[:3]
    tradeoffs: list[str] = [
        f"Held ₹{reserve_inr:,} ({round(constraints.reserve_pct * 100)}%) in reserve instead of committing 100% upfront.",
    ]
    if unallocated_inr > 0:
        tradeoffs.append(
            f"Left ₹{unallocated_inr:,} unallocated because no remaining eligible creator fit cleanly inside the remaining budget and constraints."
        )
    for alt in high_sub_skipped:
        tradeoffs.append(
            f"Skipped {alt['name']} ({alt['subscribers']:,} subs, ₹{alt['estimated_fee_inr']:,} est.): {alt['reasons'][0]}"
        )

    # What could prove the plan wrong (overall assumptions + per-creator checkpoint)
    risks_to_plan: list[str] = [
        (
            f"Downside scenario: if backed creators hit P10 outcomes simultaneously, total views could "
            f"fall to {total_low_views:,} (vs. {total_likely_views:,} likely and {total_high_views:,} P90 upside)."
        ),
        "All creator fees are estimates; final negotiated deliverables or integration format can shift CPV.",
        "Predictions reflect historical view/engagement patterns only — SpendSaathi does not forecast product sales, conversions, or ROI.",
    ]
    flagged_selected = [s for s in selected if s["risk_flags"]]
    for s in flagged_selected[:2]:
        risks_to_plan.append(f"{s['name']}: {s['risk_flags'][0]}")

    creator_checkpoints = [_build_creator_checkpoint(s) for s in selected]

    return {
        "budget_inr": constraints.budget_inr,
        "reserve_inr": reserve_inr,
        "investable_budget_inr": investable_inr,
        "allocated_spend_inr": allocated_spend,
        "unallocated_inr": unallocated_inr,
        "spend_plus_reserve_inr": allocated_spend + reserve_inr,
        "creator_cap_inr": creator_cap_inr,
        "max_creator_share_pct": constraints.max_creator_share_pct,
        "min_rising_share_pct": constraints.min_rising_share_pct,
        "actual_rising_spend_inr": rising_spend,
        "actual_rising_share_pct": rising_share,
        "total_predicted_low_views": total_low_views,
        "total_predicted_likely_views": total_likely_views,
        "total_predicted_high_views": total_high_views,
        "total_expected_engagements": total_expected_engagements,
        "blended_cpv_inr": blended_cpv,
        "selected_creators": selected,
        "excluded_creators": excluded_reasons,
        "tradeoffs": tradeoffs,
        "risks_to_plan": risks_to_plan,
        "creator_checkpoints": creator_checkpoints,
        "data_label": "Demo data",
        "fee_label": "estimate",
        "solver": "PuLP CBC MILP",
    }
