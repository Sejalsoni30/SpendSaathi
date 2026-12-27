"""Pydantic request and response schemas for SpendSaathi FastAPI endpoints."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class GoalParseRequest(BaseModel):
    goal_text: str = Field(..., min_length=3, max_length=800)


class PlanCreateRequest(BaseModel):
    goal_text: str = Field(..., min_length=3, max_length=800)
    budget_inr: int | None = Field(default=None, ge=10_000, le=100_000_000)
    reserve_pct: float | None = Field(default=None, ge=0.0, lt=1.0)
    max_creator_share_pct: float | None = Field(default=None, gt=0.0, le=1.0)
    min_rising_share_pct: float | None = Field(default=None, ge=0.0, le=1.0)
    locked_creator_ids: list[int] = Field(default_factory=list)
    removed_creator_ids: list[int] = Field(default_factory=list)


class PlanUpdateRequest(BaseModel):
    budget_inr: int | None = Field(default=None, ge=10_000, le=100_000_000)
    reserve_pct: float | None = Field(default=None, ge=0.0, lt=1.0)
    max_creator_share_pct: float | None = Field(default=None, gt=0.0, le=1.0)
    min_rising_share_pct: float | None = Field(default=None, ge=0.0, le=1.0)
    locked_creator_ids: list[int] | None = None
    removed_creator_ids: list[int] | None = None
    lock_creator_id: int | None = None
    unlock_creator_id: int | None = None
    remove_creator_id: int | None = None
    restore_creator_id: int | None = None
    instruction: str = Field(default="Manual constraint update", max_length=400)


class PlanResponse(BaseModel):
    plan_id: str
    status: str
    created_at: str
    updated_at: str
    goal_text: str
    parsed_goal: dict[str, Any]
    plan: dict[str, Any]
    narrative_explanation: str
    disclaimers: list[str]
    asci_reminder: dict[str, Any]
    approval: dict[str, Any] | None = None
    diff: dict[str, Any] | None = None
    revisions: list[dict[str, Any]] = Field(default_factory=list)
    messages: list[dict[str, Any]] = Field(default_factory=list)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=2, max_length=600)


class ChatResponse(BaseModel):
    reply: str
    mutated: bool
    diff: dict[str, Any] | None = None
    plan_record: PlanResponse


class ApprovePlanRequest(BaseModel):
    approved_by: str = Field(default="Campaign Manager", min_length=1, max_length=120)
    asci_acknowledged: bool = Field(...)
    note: str = Field(default="", max_length=400)
