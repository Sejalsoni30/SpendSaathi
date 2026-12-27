"""FastAPI entrypoint for SpendSaathi backend."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.schemas import (
    ApprovePlanRequest,
    ChatRequest,
    ChatResponse,
    GoalParseRequest,
    PlanCreateRequest,
    PlanResponse,
    PlanUpdateRequest,
)
from app.api.service import (
    approve_plan_record,
    create_plan_record,
    export_plan_csv,
    get_accuracy_report,
    get_creator_detail,
    get_plan_record,
    handle_plan_chat,
    list_creators,
    list_plan_records,
    reset_demo_workspace,
    update_plan_record,
)
from app.config import Settings, get_settings
from app.data.demo_seed import DEMO_DATA_LABEL, FEE_ESTIMATE_LABEL
from app.data.firebase_db import FirestoreClient
from app.data.youtube_collector import inspect_terms_conflicts
from app.llm.interpreter import interpret_goal
from app.optimiser.allocator import OptimisationError

app = FastAPI(
    title="SpendSaathi API",
    version="0.1.0",
    description=(
        "Creator sponsorship planning co-pilot backend (Indian tech YouTube creators, "
        "LightGBM quantile predictions, PuLP MILP budget optimisation)."
    ),
)

_boot_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(_boot_settings.cors_origins),
    allow_origin_regex=(
        r"^https?://(localhost|127\.0\.0\.1|\[::1\]|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+)(:\d+)?$"
        r"|^https://[a-z0-9-]+\.(?:vercel\.app|onrender\.com)$"
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def settings_dep() -> Settings:
    return get_settings()


SettingsDep = Annotated[Settings, Depends(settings_dep)]


@app.get("/health")
def health(settings: SettingsDep) -> dict:
    terms_report = inspect_terms_conflicts().to_dict()
    return {
        "status": "ok",
        "demo_mode": settings.demo_mode,
        "has_llm_key": settings.has_llm_key,
        "has_youtube_key": settings.has_youtube_key,
        "data_label": DEMO_DATA_LABEL,
        "fee_label": FEE_ESTIMATE_LABEL,
        "youtube_terms_conflicts_count": len(terms_report["conflicts"]),
    }


@app.get("/api/compliance/youtube-terms")
def youtube_terms_audit() -> dict:
    return inspect_terms_conflicts().to_dict()


@app.get("/api/firebase/status")
def api_firebase_status(settings: SettingsDep) -> dict:
    return FirestoreClient(settings).check_status()


@app.post("/api/firebase/seed")
def api_firebase_seed(settings: SettingsDep) -> dict:
    return FirestoreClient(settings).seed_demo_collections()


@app.get("/api/creators")
def api_list_creators(settings: SettingsDep) -> dict:
    creators = list_creators(settings.db_path)
    return {
        "data_label": DEMO_DATA_LABEL,
        "fee_label": FEE_ESTIMATE_LABEL,
        "count": len(creators),
        "creators": creators,
    }


@app.get("/api/creators/{creator_id}")
def api_creator_detail(creator_id: int, settings: SettingsDep) -> dict:
    detail = get_creator_detail(settings.db_path, creator_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Creator {creator_id} not found.")
    return detail


@app.get("/api/accuracy")
def api_accuracy(settings: SettingsDep) -> dict:
    return get_accuracy_report(settings.db_path)


@app.post("/api/goal/parse")
def api_parse_goal(
    payload: GoalParseRequest,
    settings: SettingsDep,
) -> dict:
    return interpret_goal(payload.goal_text, settings=settings).to_dict()


@app.get("/api/plans")
def api_list_plans(settings: SettingsDep) -> dict:
    return {"plans": list_plan_records(settings.db_path)}


@app.post("/api/plans", response_model=PlanResponse)
def api_create_plan(
    payload: PlanCreateRequest,
    settings: SettingsDep,
) -> dict:
    try:
        return create_plan_record(
            settings,
            goal_text=payload.goal_text,
            budget_inr=payload.budget_inr,
            reserve_pct=payload.reserve_pct,
            max_creator_share_pct=payload.max_creator_share_pct,
            min_rising_share_pct=payload.min_rising_share_pct,
            locked_creator_ids=payload.locked_creator_ids,
            removed_creator_ids=payload.removed_creator_ids,
        )
    except OptimisationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/plans/{plan_id}", response_model=PlanResponse)
def api_get_plan(plan_id: str, settings: SettingsDep) -> dict:
    record = get_plan_record(settings.db_path, plan_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Plan {plan_id} not found.")
    return record


@app.patch("/api/plans/{plan_id}", response_model=PlanResponse)
def api_update_plan(
    plan_id: str,
    payload: PlanUpdateRequest,
    settings: SettingsDep,
) -> dict:
    try:
        updated = update_plan_record(
            settings,
            plan_id,
            budget_inr=payload.budget_inr,
            reserve_pct=payload.reserve_pct,
            max_creator_share_pct=payload.max_creator_share_pct,
            min_rising_share_pct=payload.min_rising_share_pct,
            locked_creator_ids=payload.locked_creator_ids,
            removed_creator_ids=payload.removed_creator_ids,
            lock_creator_id=payload.lock_creator_id,
            unlock_creator_id=payload.unlock_creator_id,
            remove_creator_id=payload.remove_creator_id,
            restore_creator_id=payload.restore_creator_id,
            instruction=payload.instruction,
        )
    except OptimisationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if updated is None:
        raise HTTPException(status_code=404, detail=f"Plan {plan_id} not found.")
    return updated


@app.get("/api/plans/{plan_id}/export.csv")
def api_export_plan_csv(plan_id: str, settings: SettingsDep) -> Response:
    record = get_plan_record(settings.db_path, plan_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Plan {plan_id} not found.")
    csv_body = export_plan_csv(record)
    return Response(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="spendsaathi-{plan_id}.csv"'},
    )


@app.post("/api/plans/{plan_id}/chat", response_model=ChatResponse)
def api_plan_chat(
    plan_id: str,
    payload: ChatRequest,
    settings: SettingsDep,
) -> dict:
    res = handle_plan_chat(settings, plan_id, payload.message)
    if res is None:
        raise HTTPException(status_code=404, detail=f"Plan {plan_id} not found.")
    return res


@app.post("/api/demo/reset")
def api_reset_demo(settings: SettingsDep) -> dict:
    return reset_demo_workspace(settings)


@app.post("/api/plans/{plan_id}/approve", response_model=PlanResponse)
def api_approve_plan(
    plan_id: str,
    payload: ApprovePlanRequest,
    settings: SettingsDep,
) -> dict:
    try:
        approved = approve_plan_record(
            settings,
            plan_id,
            approved_by=payload.approved_by,
            asci_acknowledged=payload.asci_acknowledged,
            note=payload.note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if approved is None:
        raise HTTPException(status_code=404, detail=f"Plan {plan_id} not found.")
    return approved
