"""
Admin Panel Router — Control Plane for Autonomous Execution, Server Scheduler,
Risk Circuit Breakers, Bankroll Limits, Order Approval Queue & Security Audit Trail.
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.application.workflows.autonomous_workflow import workflow_service
from app.domain.entities.models import ExecutionMode, OrderStatus, utc_now
from app.infrastructure.persistence.database import get_db
from app.infrastructure.persistence.orm_models import (
    AuditLogORM,
    ExecutionOrderORM,
    SystemConfigORM,
)
from app.infrastructure.scheduler.watching_engine import watching_engine


router = APIRouter(prefix="/api/admin", tags=["Admin Panel"])


class AdminConfigUpdate(BaseModel):
    execution_mode: str = Field(default="AUTONOMOUS_PAPER")
    currency: str = Field(default="MZN")
    initial_bankroll: float = Field(gt=0)
    current_bankroll: float = Field(ge=0)
    kelly_fraction: float = Field(gt=0.01, le=1.0)
    max_stake_pct: float = Field(gt=0.001, le=0.25)
    max_daily_exposure_pct: float = Field(gt=0.01, le=0.50)
    daily_stop_loss_pct: float = Field(gt=0.01, le=0.50)
    weekly_stop_loss_pct: float = Field(gt=0.02, le=0.75)
    max_consecutive_losses: int = Field(ge=1, le=25)
    min_expected_value: float = Field(ge=0.005, le=0.50)
    min_confidence_score: float = Field(ge=0.35, le=0.95)
    kill_switch_active: bool = False
    agent_cycle_minutes: int = Field(ge=1, le=240)
    bookmaker_name: str = Field(default="Betway Mozambique")
    bookmaker_target_url: str


def _serialize_config(cfg: SystemConfigORM) -> dict[str, Any]:
    return {
        "execution_mode": cfg.execution_mode,
        "currency": cfg.currency,
        "initial_bankroll": cfg.initial_bankroll,
        "current_bankroll": cfg.current_bankroll,
        "kelly_fraction": cfg.kelly_fraction,
        "max_stake_pct": cfg.max_stake_pct,
        "max_daily_exposure_pct": cfg.max_daily_exposure_pct,
        "daily_stop_loss_pct": cfg.daily_stop_loss_pct,
        "weekly_stop_loss_pct": cfg.weekly_stop_loss_pct,
        "max_consecutive_losses": cfg.max_consecutive_losses,
        "min_expected_value": cfg.min_expected_value,
        "min_confidence_score": cfg.min_confidence_score,
        "kill_switch_active": cfg.kill_switch_active,
        "scheduler_enabled": cfg.scheduler_enabled,
        "sync_interval_minutes": cfg.sync_interval_minutes,
        "agent_cycle_minutes": cfg.agent_cycle_minutes,
        "bookmaker_name": cfg.bookmaker_name,
        "bookmaker_target_url": cfg.bookmaker_target_url,
        "updated_at": cfg.updated_at.isoformat() if cfg.updated_at else None,
    }


@router.get("/overview")
def get_admin_overview(db: Session = Depends(get_db)) -> dict[str, Any]:
    cfg = db.get(SystemConfigORM, 1)
    assert cfg is not None
    orders = db.query(ExecutionOrderORM).order_by(ExecutionOrderORM.created_at.desc()).all()
    logs = db.query(AuditLogORM).order_by(AuditLogORM.created_at.desc()).limit(60).all()

    status_counts: dict[str, int] = {}
    for o in orders:
        status_counts[o.status] = status_counts.get(o.status, 0) + 1

    return {
        "config": _serialize_config(cfg),
        "scheduler": watching_engine.status_snapshot(),
        "data_sources": workflow_service.collector.source_health,
        "orders_summary": {
            "total_orders": len(orders),
            "by_status": status_counts,
        },
        "recent_audit_logs": [
            {
                "id": lg.id,
                "category": lg.category,
                "level": lg.level,
                "actor": lg.actor,
                "message": lg.message,
                "details": json.loads(lg.details_json or "{}"),
                "created_at": lg.created_at.isoformat() if lg.created_at else None,
            }
            for lg in logs
        ],
    }


@router.put("/config")
def update_admin_config(
    payload: AdminConfigUpdate,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    valid_modes = {m.value for m in ExecutionMode}
    mode = payload.execution_mode.upper()
    if mode not in valid_modes:
        raise HTTPException(status_code=400, detail=f"Invalid execution_mode. Must be one of {valid_modes}.")

    cfg = db.get(SystemConfigORM, 1)
    assert cfg is not None

    cfg.execution_mode = mode
    cfg.currency = payload.currency.upper()
    cfg.initial_bankroll = payload.initial_bankroll
    cfg.current_bankroll = payload.current_bankroll
    cfg.kelly_fraction = payload.kelly_fraction
    cfg.max_stake_pct = payload.max_stake_pct
    cfg.max_daily_exposure_pct = payload.max_daily_exposure_pct
    cfg.daily_stop_loss_pct = payload.daily_stop_loss_pct
    cfg.weekly_stop_loss_pct = payload.weekly_stop_loss_pct
    cfg.max_consecutive_losses = payload.max_consecutive_losses
    cfg.min_expected_value = payload.min_expected_value
    cfg.min_confidence_score = payload.min_confidence_score
    cfg.kill_switch_active = payload.kill_switch_active
    cfg.agent_cycle_minutes = payload.agent_cycle_minutes
    cfg.bookmaker_name = payload.bookmaker_name
    cfg.bookmaker_target_url = payload.bookmaker_target_url
    cfg.updated_at = utc_now()

    watching_engine.update_intervals(payload.agent_cycle_minutes)
    workflow_service.log_audit(
        db,
        category="ADMIN",
        actor="AdminPanel",
        level="WARN" if payload.kill_switch_active else "INFO",
        message=(
            f"Updated platform configuration: mode={mode}, bankroll={cfg.current_bankroll:.2f} {cfg.currency}, "
            f"kill_switch={cfg.kill_switch_active}, cycle={cfg.agent_cycle_minutes}m."
        ),
    )
    db.commit()
    return {"status": "UPDATED", "config": _serialize_config(cfg)}


@router.post("/scheduler/{action}")
async def control_scheduler(action: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    act = action.lower()
    if act == "pause":
        snap = watching_engine.pause()
    elif act == "resume":
        snap = watching_engine.resume()
    elif act == "stop":
        snap = watching_engine.stop()
    elif act == "trigger":
        res = await workflow_service.execute_full_cycle(trigger_source="AdminPanelTrigger")
        return {"action": "trigger", "cycle_result": res, "scheduler": watching_engine.status_snapshot()}
    else:
        raise HTTPException(status_code=400, detail="Action must be pause, resume, stop, or trigger.")

    workflow_service.log_audit(
        db,
        category="ADMIN",
        actor="AdminPanel",
        message=f"Background scheduler action executed: {act.upper()} -> state={snap['engine_state']}",
    )
    db.commit()
    return {"action": act, "scheduler": snap}


@router.get("/orders")
def list_execution_orders(
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    q = db.query(ExecutionOrderORM)
    if status:
        q = q.filter(ExecutionOrderORM.status == status.upper())
    rows = q.order_by(ExecutionOrderORM.created_at.desc()).limit(150).all()
    cfg = db.get(SystemConfigORM, 1)
    currency = cfg.currency if cfg else "MZN"

    return {
        "count": len(rows),
        "currency": currency,
        "orders": [
            {
                "id": o.id,
                "match_id": o.match_id,
                "home_team": o.home_team,
                "away_team": o.away_team,
                "competition": o.competition,
                "kickoff_utc": o.kickoff_utc.isoformat() if o.kickoff_utc else None,
                "market": o.market,
                "selection": o.selection,
                "bookmaker": o.bookmaker,
                "bookmaker_url": o.bookmaker_url,
                "execution_mode": o.execution_mode,
                "status": o.status,
                "decimal_odds": o.decimal_odds,
                "model_probability": o.model_probability,
                "expected_value": o.expected_value,
                "stake_pct": o.stake_pct,
                "stake_amount": o.stake_amount,
                "potential_payout": o.potential_payout,
                "realized_pnl": o.realized_pnl,
                "notes": o.notes,
                "created_at": o.created_at.isoformat() if o.created_at else None,
                "settled_at": o.settled_at.isoformat() if o.settled_at else None,
            }
            for o in rows
        ],
    }


@router.post("/orders/{order_id}/{action}")
def manage_order(
    order_id: int,
    action: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    order = db.get(ExecutionOrderORM, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail=f"Order #{order_id} not found.")

    act = action.lower()
    if act == "approve":
        if order.status != OrderStatus.QUEUED_FOR_APPROVAL.value:
            raise HTTPException(status_code=400, detail="Only QUEUED_FOR_APPROVAL orders can be approved.")
        order.status = OrderStatus.APPROVED_MANUAL.value
        order.notes = f"{order.notes} | Explicitly approved by human operator."
    elif act == "reject":
        if order.status != OrderStatus.QUEUED_FOR_APPROVAL.value:
            raise HTTPException(status_code=400, detail="Only QUEUED_FOR_APPROVAL orders can be rejected.")
        order.status = OrderStatus.REJECTED_MANUAL.value
        order.notes = f"{order.notes} | Rejected by human operator."
    elif act == "void":
        if order.status in (OrderStatus.SETTLED_WON.value, OrderStatus.SETTLED_LOST.value):
            raise HTTPException(status_code=400, detail="Already settled orders cannot be voided.")
        order.status = OrderStatus.VOID.value
    else:
        raise HTTPException(status_code=400, detail="Action must be approve, reject, or void.")

    workflow_service.log_audit(
        db,
        category="EXECUTION",
        actor="HumanOperator",
        message=f"Order #{order.id} ({order.home_team} vs {order.away_team}) -> {order.status}",
    )
    db.commit()
    return {"id": order.id, "status": order.status}


@router.get("/audit-logs")
def get_audit_logs(
    category: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    q = db.query(AuditLogORM)
    if category:
        q = q.filter(AuditLogORM.category == category.upper())
    rows = q.order_by(AuditLogORM.created_at.desc()).limit(limit).all()
    return {
        "count": len(rows),
        "logs": [
            {
                "id": r.id,
                "category": r.category,
                "level": r.level,
                "actor": r.actor,
                "message": r.message,
                "details": json.loads(r.details_json or "{}"),
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }
