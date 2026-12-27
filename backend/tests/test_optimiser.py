"""Step 4 tests: PuLP optimiser constraints, caps, reserve, rising share, lock & remove."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.optimiser.allocator import (
    OptimisationConstraints,
    OptimisationError,
    load_creator_candidates,
    optimise_budget,
)


def _setup_candidates(tmp_path: Path) -> list[dict]:
    db_path = tmp_path / "opt_test.db"
    return load_creator_candidates(db_path)


def test_default_budget_respects_all_invariants(tmp_path: Path) -> None:
    candidates = _setup_candidates(tmp_path)
    constraints = OptimisationConstraints(
        budget_inr=1_000_000,
        reserve_pct=0.10,
        max_creator_share_pct=0.35,
        min_rising_share_pct=0.25,
    )
    plan = optimise_budget(candidates, constraints)

    assert plan["budget_inr"] == 1_000_000
    assert plan["reserve_inr"] == 100_000
    assert plan["spend_plus_reserve_inr"] == plan["allocated_spend_inr"] + plan["reserve_inr"]
    assert plan["spend_plus_reserve_inr"] <= plan["budget_inr"]
    assert plan["actual_rising_share_pct"] >= 0.25
    assert len(plan["selected_creators"]) >= 3

    cap = round(1_000_000 * 0.35)
    for creator in plan["selected_creators"]:
        assert creator["allocated_inr"] <= cap
        assert creator["fee_label"] == "estimate"
        assert creator["data_source"] == "Demo data"

    # Legacy 4.2L creator exceeds 3.5L cap and should appear in excluded_creators with explanation
    aarav = next(c for c in plan["excluded_creators"] if "Aarav" in c["name"])
    assert any("cap" in r.lower() for r in aarav["reasons"])


def test_budget_cut_to_six_lakh_remains_valid(tmp_path: Path) -> None:
    candidates = _setup_candidates(tmp_path)
    plan_10l = optimise_budget(candidates, OptimisationConstraints(budget_inr=1_000_000))
    plan_6l = optimise_budget(candidates, OptimisationConstraints(budget_inr=600_000))

    assert plan_6l["reserve_inr"] == 60_000
    assert plan_6l["spend_plus_reserve_inr"] <= 600_000
    assert plan_6l["allocated_spend_inr"] <= 540_000
    assert plan_6l["actual_rising_share_pct"] >= 0.25
    assert plan_6l["allocated_spend_inr"] < plan_10l["allocated_spend_inr"]
    for creator in plan_6l["selected_creators"]:
        assert creator["allocated_inr"] <= round(600_000 * 0.35)


def test_lock_and_remove_constraints(tmp_path: Path) -> None:
    candidates = _setup_candidates(tmp_path)
    by_name = {c["name"]: c for c in candidates}

    # Lock a rising creator and remove a creator that would normally be attractive
    locked_id = by_name["KiranByte Rising"]["id"]
    removed_id = by_name["PixelBazaar Labs"]["id"]

    plan = optimise_budget(
        candidates,
        OptimisationConstraints(
            budget_inr=1_000_000,
            locked_creator_ids=(locked_id,),
            removed_creator_ids=(removed_id,),
        ),
    )

    selected_ids = {c["id"] for c in plan["selected_creators"]}
    assert locked_id in selected_ids
    assert removed_id not in selected_ids

    removed_entry = next(c for c in plan["excluded_creators"] if c["creator_id"] == removed_id)
    assert any("remove" in r.lower() for r in removed_entry["reasons"])


def test_infeasible_lock_raises_clear_error(tmp_path: Path) -> None:
    candidates = _setup_candidates(tmp_path)
    # Aarav Gadgets Hindi fee is ₹4,20,000, exceeding 35% of ₹10,00,000 (₹3,50,000)
    aarav_id = next(c["id"] for c in candidates if "Aarav" in c["name"])
    with pytest.raises(OptimisationError, match="single-creator cap"):
        optimise_budget(
            candidates,
            OptimisationConstraints(budget_inr=1_000_000, locked_creator_ids=(aarav_id,)),
        )

    # Locking and removing the same creator fails cleanly
    with pytest.raises(OptimisationError, match="both locked and removed"):
        optimise_budget(
            candidates,
            OptimisationConstraints(
                budget_inr=1_000_000,
                locked_creator_ids=(1,),
                removed_creator_ids=(1,),
            ),
        )


def test_tiny_budget_never_exceeds_budget_invariant(tmp_path: Path) -> None:
    candidates = _setup_candidates(tmp_path)
    for tiny_budget in (30_000, 120_000):
        plan = optimise_budget(candidates, OptimisationConstraints(budget_inr=tiny_budget))
        assert plan["spend_plus_reserve_inr"] == plan["allocated_spend_inr"] + plan["reserve_inr"]
        assert plan["spend_plus_reserve_inr"] <= tiny_budget
