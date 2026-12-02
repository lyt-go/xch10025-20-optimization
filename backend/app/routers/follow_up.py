"""待跟进处置接口：列表、事件详情、办理动作和巡护/评估回查。"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Body, Query

from app.services.follow_up import follow_up_service

router = APIRouter(prefix="/api", tags=["待跟进处置"])


def _action(event_ref: Any, payload: dict[str, Any]):
    body = dict(payload or {})
    body.setdefault("event_id", event_ref)
    entry, message = follow_up_service.run_action(body)
    return {"ok": entry is not None, "message": message, "entry": entry}


@router.get("/follow-up")
@router.get("/follow-up/events")
@router.get("/follow_up")
@router.get("/follow_up/events")
def list_follow_up(
    keyword: str | None = Query(default=None, description="按路线名称、现场或事件编号检索"),
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=200),
) -> dict[str, Any]:
    items, total = follow_up_service.list_events(
        keyword=keyword, status=status, page=page, size=size)
    return {"items": items, "total": total, "page": page, "size": size}


@router.get("/follow-up/events/{event_ref}")
@router.get("/follow_up/events/{event_ref}")
@router.get("/follow-up/{event_ref}")
@router.get("/follow_up/{event_ref}")
def event_detail(event_ref: str) -> dict[str, Any]:
    event = follow_up_service.find_event(event_ref)
    return {"found": event is not None, "event": follow_up_service.detail(event) if event else None}


@router.post("/follow-up/events/{event_ref}/actions")
@router.post("/follow_up/events/{event_ref}/actions")
@router.post("/follow-up/{event_ref}/actions")
@router.post("/follow_up/{event_ref}/actions")
def event_action(event_ref: str, payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    return _action(event_ref, payload)


@router.get("/follow-up/patrol/{record_id}")
@router.get("/follow_up/patrol/{record_id}")
def patrol_detail(record_id: int) -> dict[str, Any]:
    return {"found": False, "detail": None} if follow_up_service.patrol_detail(record_id) is None else {
        "found": True,
        "detail": follow_up_service.patrol_detail(record_id),
    }


@router.get("/follow-up/assessment/{assessment_id}")
@router.get("/follow_up/assessment/{assessment_id}")
def assessment_detail(assessment_id: int) -> dict[str, Any]:
    detail = follow_up_service.assessment_detail(assessment_id)
    return {"found": detail is not None, "detail": detail}


@router.get("/{module}/{entry_id}/review")
def module_review(module: str, entry_id: int) -> dict[str, Any]:
    """从巡护或威胁评估详情页回查实际办结事实和待补证事项。"""
    if module == "patrol_record":
        detail = follow_up_service.patrol_detail(entry_id)
    elif module == "threat_assessment":
        detail = follow_up_service.assessment_detail(entry_id)
    else:
        detail = None
    return {"found": detail is not None, "detail": detail}


@router.post("/follow-up/assessment/{assessment_id}/actions")
@router.post("/follow_up/assessment/{assessment_id}/actions")
def assessment_action(
    assessment_id: int,
    payload: dict[str, Any] = Body(default={}),
    event_ref: Optional[str] = Query(default=None),
) -> dict[str, Any]:
    body = dict(payload or {})
    body.setdefault("assessment_id", assessment_id)
    if event_ref is not None:
        body.setdefault("event_id", event_ref)
    if body.get("event_id") is None:
        detail = follow_up_service.assessment_detail(assessment_id)
        assessment = detail["assessment"] if detail else None
        body["event_id"] = assessment.get("事件") if assessment else None
    entry, message = follow_up_service.run_action(body)
    return {"ok": entry is not None, "message": message, "entry": entry}
