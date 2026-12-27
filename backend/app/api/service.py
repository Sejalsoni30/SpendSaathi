"""Application service layer orchestrating data, LightGBM, PuLP, and persistence."""

from __future__ import annotations

import csv
import io
import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.config import Settings
from app.data.database import db_session
from app.data.demo_seed import DEMO_DATA_LABEL, FEE_ESTIMATE_LABEL
from app.data.firebase_db import FirestoreClient
from app.llm.chat import ASCI_DISCLOSURE_REMINDER, interpret_chat_command
from app.llm.interpreter import build_plan_narrative, format_inr, interpret_goal
from app.ml.predictor import ensure_model_ready
from app.optimiser.allocator import (
    OptimisationConstraints,
    OptimisationError,
    load_creator_candidates,
    optimise_budget,
)

STANDARD_DISCLAIMERS = [
    "Demo data: synthetic Indian tech YouTube creator records for demonstration.",
    "Creator fees are planning estimates, not confirmed creator rate cards.",
    "SpendSaathi forecasts views and engagement only; it makes no sales, conversion, or ROI claims.",
    "Anomaly flags highlight engagement-to-view ratios for human review, never certain fraud detection.",
]


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def compute_plan_diff(
    previous_plan: dict[str, Any],
    next_plan: dict[str, Any],
) -> dict[str, Any]:
    """Compute exact numeric and creator membership differences between plan revisions."""
    prev_selected = {c["id"]: c for c in previous_plan["selected_creators"]}
    next_selected = {c["id"]: c for c in next_plan["selected_creators"]}

    kept: list[dict[str, Any]] = []
    reduced: list[dict[str, Any]] = []
    expanded: list[dict[str, Any]] = []

    for cid in sorted(set(prev_selected).intersection(set(next_selected))):
        prev_c = prev_selected[cid]
        next_c = next_selected[cid]
        prev_alloc = int(prev_c["allocated_inr"])
        next_alloc = int(next_c["allocated_inr"])
        entry = {
            "creator_id": cid,
            "name": next_c["name"],
            "allocated_before_inr": prev_alloc,
            "allocated_after_inr": next_alloc,
            "delta_inr": next_alloc - prev_alloc,
            "tier_before": prev_c.get("allocation_label", "Dedicated video"),
            "tier_after": next_c.get("allocation_label", "Dedicated video"),
            "likely_views_before": int(prev_c["predicted_likely_views"]),
            "likely_views_after": int(next_c["predicted_likely_views"]),
        }
        if next_alloc < prev_alloc:
            reduced.append(entry)
        elif next_alloc > prev_alloc:
            expanded.append(entry)
        else:
            kept.append(entry)

    added = [
        {
            "creator_id": cid,
            "name": next_selected[cid]["name"],
            "allocated_inr": next_selected[cid]["allocated_inr"],
            "tier_after": next_selected[cid].get("allocation_label", "Dedicated video"),
            "predicted_likely_views": next_selected[cid]["predicted_likely_views"],
        }
        for cid in sorted(set(next_selected) - set(prev_selected))
    ]
    dropped = [
        {
            "creator_id": cid,
            "name": prev_selected[cid]["name"],
            "allocated_inr": prev_selected[cid]["allocated_inr"],
            "tier_before": prev_selected[cid].get("allocation_label", "Dedicated video"),
            "predicted_likely_views": prev_selected[cid]["predicted_likely_views"],
        }
        for cid in sorted(set(prev_selected) - set(next_selected))
    ]

    return {
        "budget_before_inr": previous_plan["budget_inr"],
        "budget_after_inr": next_plan["budget_inr"],
        "budget_delta_inr": next_plan["budget_inr"] - previous_plan["budget_inr"],
        "allocated_spend_before_inr": previous_plan["allocated_spend_inr"],
        "allocated_spend_after_inr": next_plan["allocated_spend_inr"],
        "allocated_spend_delta_inr": (
            next_plan["allocated_spend_inr"] - previous_plan["allocated_spend_inr"]
        ),
        "reserve_before_inr": previous_plan["reserve_inr"],
        "reserve_after_inr": next_plan["reserve_inr"],
        "likely_views_before": previous_plan["total_predicted_likely_views"],
        "likely_views_after": next_plan["total_predicted_likely_views"],
        "likely_views_delta": (
            next_plan["total_predicted_likely_views"]
            - previous_plan["total_predicted_likely_views"]
        ),
        "creators_before_count": len(prev_selected),
        "creators_after_count": len(next_selected),
        "kept_creators": kept,
        "reduced_creators": reduced,
        "expanded_creators": expanded,
        "added_creators": added,
        "dropped_creators": dropped,
    }


def list_creators(db_path: Path) -> list[dict[str, Any]]:
    """Return all creators enriched with their latest LightGBM forecast."""
    return load_creator_candidates(db_path)


def get_creator_detail(db_path: Path, creator_id: int) -> dict[str, Any] | None:
    """Return full creator metadata, latest predictions, and chronological video history."""
    candidates = load_creator_candidates(db_path)
    match = next((c for c in candidates if int(c["id"]) == creator_id), None)
    if match is None:
        return None

    with db_session(db_path) as conn:
        videos = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM videos WHERE creator_id = ? ORDER BY published_at DESC;",
                (creator_id,),
            ).fetchall()
        ]
    return {
        "creator": match,
        "videos": videos,
        "data_label": DEMO_DATA_LABEL,
        "fee_label": FEE_ESTIMATE_LABEL,
    }


def get_accuracy_report(db_path: Path) -> dict[str, Any]:
    """Return persisted chronological backtest metrics vs median-10 baseline."""
    return ensure_model_ready(db_path)


def create_plan_record(
    settings: Settings,
    *,
    goal_text: str,
    budget_inr: int | None = None,
    reserve_pct: float | None = None,
    max_creator_share_pct: float | None = None,
    min_rising_share_pct: float | None = None,
    locked_creator_ids: list[int] | None = None,
    removed_creator_ids: list[int] | None = None,
) -> dict[str, Any]:
    """Parse goal, optimise allocation, persist to SQLite, and return structured plan."""
    parsed = interpret_goal(goal_text, settings=settings)
    parsed_dict = parsed.to_dict()

    effective_budget = budget_inr if budget_inr is not None else parsed.budget_inr
    effective_reserve = reserve_pct if reserve_pct is not None else parsed.reserve_pct
    effective_cap = (
        max_creator_share_pct
        if max_creator_share_pct is not None
        else parsed.max_creator_share_pct
    )
    effective_rising = (
        min_rising_share_pct
        if min_rising_share_pct is not None
        else parsed.min_rising_share_pct
    )
    locked = tuple(sorted(set(locked_creator_ids or [])))
    removed = tuple(sorted(set(removed_creator_ids or [])))

    parsed_dict["budget_inr"] = effective_budget
    parsed_dict["reserve_pct"] = effective_reserve
    parsed_dict["max_creator_share_pct"] = effective_cap
    parsed_dict["min_rising_share_pct"] = effective_rising
    parsed_dict["locked_creator_ids"] = list(locked)
    parsed_dict["removed_creator_ids"] = list(removed)

    candidates = load_creator_candidates(settings.db_path)
    constraints = OptimisationConstraints(
        budget_inr=effective_budget,
        reserve_pct=effective_reserve,
        max_creator_share_pct=effective_cap,
        min_rising_share_pct=effective_rising,
        locked_creator_ids=locked,
        removed_creator_ids=removed,
        target_niches=parsed.target_niches,
        target_languages=parsed.target_languages,
        target_tags=parsed.target_tags,
        risk_aversion=parsed.risk_aversion,
    )
    plan_payload = optimise_budget(candidates, constraints)
    narrative = build_plan_narrative(plan_payload, parsed_dict)

    plan_id = f"plan_{uuid.uuid4().hex[:10]}"
    now = _utc_now()
    revision_entry = {
        "revision_no": 1,
        "created_at": now,
        "instruction": goal_text,
        "diff": None,
    }

    with db_session(settings.db_path) as conn:
        conn.execute(
            """
            INSERT INTO plans (
                plan_id, created_at, updated_at, goal_text, parsed_goal_json,
                budget_inr, reserve_inr, allocated_spend_inr, status, plan_payload_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                plan_id,
                now,
                now,
                goal_text,
                json.dumps(parsed_dict),
                plan_payload["budget_inr"],
                plan_payload["reserve_inr"],
                plan_payload["allocated_spend_inr"],
                "draft",
                json.dumps(plan_payload),
            ),
        )
        conn.execute(
            """
            INSERT INTO plan_revisions (
                plan_id, revision_no, created_at, instruction, diff_json, plan_payload_json
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                plan_id,
                1,
                now,
                goal_text,
                json.dumps({}),
                json.dumps(plan_payload),
            ),
        )

    record = {
        "plan_id": plan_id,
        "status": "draft",
        "created_at": now,
        "updated_at": now,
        "goal_text": goal_text,
        "parsed_goal": parsed_dict,
        "plan": plan_payload,
        "narrative_explanation": narrative,
        "disclaimers": list(STANDARD_DISCLAIMERS),
        "asci_reminder": ASCI_DISCLOSURE_REMINDER,
        "approval": None,
        "diff": None,
        "revisions": [revision_entry],
        "messages": [],
    }
    FirestoreClient(settings).sync_plan_snapshot(record)
    return record


def get_plan_record(db_path: Path, plan_id: str) -> dict[str, Any] | None:
    """Fetch persisted plan and revision history by ID."""
    ensure_model_ready(db_path)
    with db_session(db_path) as conn:
        row = conn.execute("SELECT * FROM plans WHERE plan_id = ?;", (plan_id,)).fetchone()
        if not row:
            return None
        revs = conn.execute(
            "SELECT revision_no, created_at, instruction, diff_json FROM plan_revisions "
            "WHERE plan_id = ? ORDER BY revision_no ASC;",
            (plan_id,),
        ).fetchall()
        msgs = conn.execute(
            "SELECT id, role, content, diff_json, created_at FROM plan_messages "
            "WHERE plan_id = ? ORDER BY id ASC;",
            (plan_id,),
        ).fetchall()

    parsed_dict = json.loads(row["parsed_goal_json"])
    plan_payload = json.loads(row["plan_payload_json"])
    revisions = [
        {
            "revision_no": r["revision_no"],
            "created_at": r["created_at"],
            "instruction": r["instruction"],
            "diff": json.loads(r["diff_json"]) if r["diff_json"] != "{}" else None,
        }
        for r in revs
    ]
    messages = [
        {
            "id": m["id"],
            "role": m["role"],
            "content": m["content"],
            "diff": json.loads(m["diff_json"]) if m["diff_json"] else None,
            "created_at": m["created_at"],
        }
        for m in msgs
    ]
    return {
        "plan_id": row["plan_id"],
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "goal_text": row["goal_text"],
        "parsed_goal": parsed_dict,
        "plan": plan_payload,
        "narrative_explanation": build_plan_narrative(plan_payload, parsed_dict),
        "disclaimers": list(STANDARD_DISCLAIMERS),
        "asci_reminder": ASCI_DISCLOSURE_REMINDER,
        "approval": parsed_dict.get("approval"),
        "diff": revisions[-1]["diff"] if revisions else None,
        "revisions": revisions,
        "messages": messages,
    }


def list_plan_records(db_path: Path) -> list[dict[str, Any]]:
    """List saved plans sorted newest first."""
    ensure_model_ready(db_path)
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT plan_id, status, created_at, updated_at, goal_text,
                   budget_inr, reserve_inr, allocated_spend_inr
            FROM plans ORDER BY id DESC LIMIT 25;
            """
        ).fetchall()
    return [dict(r) for r in rows]


def update_plan_record(
    settings: Settings,
    plan_id: str,
    *,
    budget_inr: int | None = None,
    reserve_pct: float | None = None,
    max_creator_share_pct: float | None = None,
    min_rising_share_pct: float | None = None,
    locked_creator_ids: list[int] | None = None,
    removed_creator_ids: list[int] | None = None,
    lock_creator_id: int | None = None,
    unlock_creator_id: int | None = None,
    remove_creator_id: int | None = None,
    restore_creator_id: int | None = None,
    instruction: str = "Constraint update",
) -> dict[str, Any] | None:
    """Re-optimise an existing plan under updated constraints and store before/after diff."""
    existing = get_plan_record(settings.db_path, plan_id)
    if existing is None:
        return None

    parsed_dict = dict(existing["parsed_goal"])
    prev_plan = existing["plan"]

    locked = set(parsed_dict.get("locked_creator_ids", []))
    removed = set(parsed_dict.get("removed_creator_ids", []))

    if locked_creator_ids is not None:
        locked = set(locked_creator_ids)
    if removed_creator_ids is not None:
        removed = set(removed_creator_ids)
    if lock_creator_id is not None:
        locked.add(lock_creator_id)
        removed.discard(lock_creator_id)
    if unlock_creator_id is not None:
        locked.discard(unlock_creator_id)
    if remove_creator_id is not None:
        removed.add(remove_creator_id)
        locked.discard(remove_creator_id)
    if restore_creator_id is not None:
        removed.discard(restore_creator_id)

    new_budget = budget_inr if budget_inr is not None else int(parsed_dict["budget_inr"])
    new_reserve = reserve_pct if reserve_pct is not None else float(parsed_dict["reserve_pct"])
    new_cap = (
        max_creator_share_pct
        if max_creator_share_pct is not None
        else float(parsed_dict["max_creator_share_pct"])
    )
    new_rising = (
        min_rising_share_pct
        if min_rising_share_pct is not None
        else float(parsed_dict["min_rising_share_pct"])
    )

    parsed_dict["budget_inr"] = new_budget
    parsed_dict["reserve_pct"] = new_reserve
    parsed_dict["max_creator_share_pct"] = new_cap
    parsed_dict["min_rising_share_pct"] = new_rising
    parsed_dict["locked_creator_ids"] = sorted(locked)
    parsed_dict["removed_creator_ids"] = sorted(removed)
    parsed_dict.pop("approval", None)

    candidates = load_creator_candidates(settings.db_path)
    constraints = OptimisationConstraints(
        budget_inr=new_budget,
        reserve_pct=new_reserve,
        max_creator_share_pct=new_cap,
        min_rising_share_pct=new_rising,
        locked_creator_ids=tuple(sorted(locked)),
        removed_creator_ids=tuple(sorted(removed)),
        target_niches=tuple(parsed_dict.get("target_niches", [])),
        target_languages=tuple(parsed_dict.get("target_languages", [])),
        target_tags=tuple(parsed_dict.get("target_tags", [])),
        risk_aversion=float(parsed_dict.get("risk_aversion", 0.45)),
    )
    next_plan = optimise_budget(candidates, constraints)
    diff = compute_plan_diff(prev_plan, next_plan)
    now = _utc_now()
    next_rev_no = (existing["revisions"][-1]["revision_no"] + 1) if existing["revisions"] else 1

    with db_session(settings.db_path) as conn:
        # Updating a plan resets status to 'draft' so manager re-approves after changes
        conn.execute(
            """
            UPDATE plans
            SET updated_at = ?, parsed_goal_json = ?, budget_inr = ?,
                reserve_inr = ?, allocated_spend_inr = ?, status = 'draft',
                plan_payload_json = ?
            WHERE plan_id = ?;
            """,
            (
                now,
                json.dumps(parsed_dict),
                next_plan["budget_inr"],
                next_plan["reserve_inr"],
                next_plan["allocated_spend_inr"],
                json.dumps(next_plan),
                plan_id,
            ),
        )
        conn.execute(
            """
            INSERT INTO plan_revisions (
                plan_id, revision_no, created_at, instruction, diff_json, plan_payload_json
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                plan_id,
                next_rev_no,
                now,
                instruction,
                json.dumps(diff),
                json.dumps(next_plan),
            ),
        )

    updated = get_plan_record(settings.db_path, plan_id)
    assert updated is not None
    updated["diff"] = diff
    FirestoreClient(settings).sync_plan_snapshot(updated)
    return updated


def handle_plan_chat(
    settings: Settings,
    plan_id: str,
    message: str,
) -> dict[str, Any] | None:
    """Process a conversational question or edit on a plan and persist chat history."""
    existing = get_plan_record(settings.db_path, plan_id)
    if existing is None:
        return None

    candidates = load_creator_candidates(settings.db_path)
    action = interpret_chat_command(message, existing, candidates, settings=settings)

    now = _utc_now()
    reply_text = ""
    diff: dict[str, Any] | None = None
    mutated = False

    if action["kind"] == "answer":
        reply_text = action["reply"]
    else:
        try:
            patch = action["patch"]
            updated = update_plan_record(settings, plan_id, **patch)
            assert updated is not None
            diff = updated["diff"]
            mutated = True
            kept_str = (
                ", ".join(c["name"] for c in diff["kept_creators"])
                if diff and diff["kept_creators"]
                else "none"
            )
            reduced_str = (
                ", ".join(
                    f"{c['name']} ({format_inr(c['allocated_before_inr'])} → {format_inr(c['allocated_after_inr'])})"
                    for c in diff["reduced_creators"]
                )
                if diff and diff["reduced_creators"]
                else "none"
            )
            added_str = (
                ", ".join(c["name"] for c in diff["added_creators"])
                if diff and diff["added_creators"]
                else "none"
            )
            dropped_str = (
                ", ".join(c["name"] for c in diff["dropped_creators"])
                if diff and diff["dropped_creators"]
                else "none"
            )
            reply_text = (
                f"Updated plan via PuLP: budget {format_inr(diff['budget_before_inr'])} → "
                f"{format_inr(diff['budget_after_inr'])}, allocated spend "
                f"{format_inr(diff['allocated_spend_before_inr'])} → "
                f"{format_inr(diff['allocated_spend_after_inr'])}, likely views "
                f"{diff['likely_views_before']:,} → {diff['likely_views_after']:,}. "
                f"Kept: {kept_str}. Reduced: {reduced_str}. Added: {added_str}. Dropped: {dropped_str}."
            )
        except OptimisationError as exc:
            reply_text = f"Could not apply that change because constraints became infeasible: {exc}"

    with db_session(settings.db_path) as conn:
        conn.execute(
            "INSERT INTO plan_messages (plan_id, role, content, diff_json, created_at) "
            "VALUES (?, ?, ?, ?, ?);",
            (plan_id, "user", message.strip(), None, now),
        )
        conn.execute(
            "INSERT INTO plan_messages (plan_id, role, content, diff_json, created_at) "
            "VALUES (?, ?, ?, ?, ?);",
            (plan_id, "assistant", reply_text, json.dumps(diff) if diff else None, now),
        )

    final_record = get_plan_record(settings.db_path, plan_id)
    assert final_record is not None
    if diff is not None:
        final_record["diff"] = diff
    return {
        "reply": reply_text,
        "mutated": mutated,
        "diff": diff,
        "plan_record": final_record,
    }


def approve_plan_record(
    settings: Settings,
    plan_id: str,
    *,
    approved_by: str,
    asci_acknowledged: bool,
    note: str = "",
) -> dict[str, Any] | None:
    """Approve a plan after mandatory ASCI disclosure acknowledgment."""
    if not asci_acknowledged:
        raise ValueError(
            "ASCI advertising-disclosure acknowledgment is required before approving a plan."
        )

    existing = get_plan_record(settings.db_path, plan_id)
    if existing is None:
        return None

    now = _utc_now()
    parsed_dict = dict(existing["parsed_goal"])
    parsed_dict["approval"] = {
        "approved_by": approved_by.strip(),
        "approved_at": now,
        "asci_acknowledged": True,
        "note": note.strip(),
    }

    with db_session(settings.db_path) as conn:
        conn.execute(
            "UPDATE plans SET status = 'approved', updated_at = ?, parsed_goal_json = ? "
            "WHERE plan_id = ?;",
            (now, json.dumps(parsed_dict), plan_id),
        )
        conn.execute(
            "INSERT INTO plan_messages (plan_id, role, content, diff_json, created_at) "
            "VALUES (?, ?, ?, ?, ?);",
            (
                plan_id,
                "assistant",
                f"Plan approved by {approved_by.strip()} with ASCI YouTube disclosure reminder acknowledged.",
                None,
                now,
            ),
        )

    approved = get_plan_record(settings.db_path, plan_id)
    assert approved is not None
    FirestoreClient(settings).sync_plan_snapshot(approved)
    return approved


def reset_demo_workspace(settings: Settings) -> dict[str, Any]:
    """Reset saved plans/chats and ensure deterministic demo creators and model are ready."""
    ensure_model_ready(settings.db_path)
    with db_session(settings.db_path) as conn:
        conn.execute("DELETE FROM plan_messages;")
        conn.execute("DELETE FROM plan_revisions;")
        conn.execute("DELETE FROM plans;")
        creator_count = int(conn.execute("SELECT COUNT(*) FROM creators;").fetchone()[0])

    return {
        "status": "reset",
        "creators": creator_count,
        "data_label": DEMO_DATA_LABEL,
        "fee_label": FEE_ESTIMATE_LABEL,
    }


def export_plan_csv(plan_record: dict[str, Any]) -> str:
    """Serialize an allocation plan to CSV with explicit Demo data and fee-estimate labels."""
    plan = plan_record["plan"]
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "plan_id",
            "plan_status",
            "budget_inr",
            "reserve_inr",
            "creator_id",
            "creator_name",
            "handle",
            "niche",
            "language",
            "subscribers",
            "is_rising",
            "is_locked",
            "allocated_fee_inr",
            "fee_label",
            "predicted_low_views",
            "predicted_likely_views",
            "predicted_high_views",
            "predicted_engagement_rate",
            "cpv_likely_inr",
            "risk_score",
            "data_source",
            "budget_formatted",
        ]
    )
    for c in plan["selected_creators"]:
        writer.writerow(
            [
                plan_record["plan_id"],
                plan_record["status"],
                plan["budget_inr"],
                plan["reserve_inr"],
                c["id"],
                c["name"],
                c["handle"],
                c["niche"],
                c["language"],
                c["subscribers"],
                c["is_rising"],
                c["is_locked"],
                c["allocated_inr"],
                c["fee_label"],
                c["predicted_low_views"],
                c["predicted_likely_views"],
                c["predicted_high_views"],
                c["predicted_engagement_rate"],
                c["cpv_likely_inr"],
                c["risk_score"],
                c["data_source"],
                format_inr(c["allocated_inr"]),
            ]
        )
    return buf.getvalue()
