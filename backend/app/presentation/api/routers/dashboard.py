"""Executive Dashboard Router — All 14 KPI metrics, charts, bankroll & live telemetry."""

from __future__ import annotations

from datetime import timedelta, timezone
import json
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.application.workflows.autonomous_workflow import workflow_service
from app.domain.entities.models import MatchStatus, OrderStatus, utc_now
from app.infrastructure.persistence.database import get_db
from app.infrastructure.persistence.orm_models import (
    ExecutionOrderORM,
    MatchORM,
    PredictionORM,
    SystemConfigORM,
)
from app.infrastructure.scheduler.watching_engine import watching_engine
from app.presentation.ws.connection_manager import event_bus


router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/overview")
def get_dashboard_overview(db: Session = Depends(get_db)) -> dict[str, Any]:
    now = utc_now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    tomorrow_start = today_start + timedelta(days=1)
    day_after_tomorrow = today_start + timedelta(days=2)
    week_end = today_start + timedelta(days=7)

    matches = db.query(MatchORM).all()
    predictions = db.query(PredictionORM).all()
    orders = db.query(ExecutionOrderORM).order_by(ExecutionOrderORM.created_at.asc()).all()
    cfg = db.get(SystemConfigORM, 1)

    matches_today = 0
    matches_tomorrow = 0
    matches_this_week = 0
    matches_live = 0
    starting_30m = 0
    starting_1h = 0
    starting_3h = 0
    comp_counts: dict[str, int] = {}

    for m in matches:
        ko = m.kickoff_utc if m.kickoff_utc.tzinfo else m.kickoff_utc.replace(tzinfo=timezone.utc)
        if today_start <= ko < tomorrow_start:
            matches_today += 1
        if tomorrow_start <= ko < day_after_tomorrow:
            matches_tomorrow += 1
        if today_start <= ko <= week_end:
            matches_this_week += 1
        if m.status == MatchStatus.LIVE.value:
            matches_live += 1

        if m.status in (MatchStatus.SCHEDULED.value, MatchStatus.STARTING_SOON.value):
            mins = (ko - now).total_seconds() / 60.0
            if 0 <= mins <= 30:
                starting_30m += 1
            if 0 <= mins <= 60:
                starting_1h += 1
            if 0 <= mins <= 180:
                starting_3h += 1

        comp_counts[m.competition] = comp_counts.get(m.competition, 0) + 1

    audited = [p for p in predictions if p.is_audited]
    awaiting = [p for p in predictions if not p.is_audited]
    value_preds = [p for p in awaiting if p.recommendation_code == "VALUE_OPPORTUNITY"]

    correct_audited = [p for p in audited if p.top_pick_correct]
    accuracy_pct = round((len(correct_audited) / len(audited)) * 100.0, 2) if audited else None
    briers = [p.brier_score for p in audited if p.brier_score is not None]
    lls = [p.log_loss for p in audited if p.log_loss is not None]

    active_orders = [
        o
        for o in orders
        if o.status
        in (
            OrderStatus.EXECUTED_PAPER.value,
            OrderStatus.EXECUTED_API.value,
            OrderStatus.APPROVED_MANUAL.value,
        )
    ]
    queued_orders = [o for o in orders if o.status == OrderStatus.QUEUED_FOR_APPROVAL.value]
    settled_orders = [
        o for o in orders if o.status in (OrderStatus.SETTLED_WON.value, OrderStatus.SETTLED_LOST.value)
    ]

    initial_bk = cfg.initial_bankroll if cfg else 50000.0
    current_bk = cfg.current_bankroll if cfg else 50000.0
    exposure_amt = round(sum(o.stake_amount for o in active_orders), 2)
    exposure_pct = round((exposure_amt / current_bk) * 100.0, 2) if current_bk > 0 else 0.0
    net_pnl = round(current_bk - initial_bk, 2)
    total_staked_settled = sum(o.stake_amount for o in settled_orders)
    roi_pct = round((net_pnl / total_staked_settled) * 100.0, 2) if total_staked_settled > 0 else 0.0

    # Bankroll progression chart
    running_bk = initial_bk
    bankroll_series = [{"label": "Initial", "bankroll": round(running_bk, 2)}]
    for idx, ord_item in enumerate(settled_orders, start=1):
        running_bk += ord_item.realized_pnl
        bankroll_series.append(
            {
                "label": f"#{idx} {ord_item.home_team[:10]}",
                "bankroll": round(running_bk, 2),
            }
        )

    # Top EV chart items
    top_ev_chart = []
    for p in sorted(predictions, key=lambda x: x.best_ev, reverse=True)[:8]:
        if p.best_ev != 0:
            top_ev_chart.append(
                {
                    "match": f"{p.home_team[:12]} vs {p.away_team[:12]}",
                    "ev_pct": round(p.best_ev * 100.0, 2),
                    "confidence_pct": round(p.consensus_confidence * 100.0, 1),
                }
            )

    comp_breakdown = [
        {"competition": k, "matches": v}
        for k, v in sorted(comp_counts.items(), key=lambda item: item[1], reverse=True)
    ]

    return {
        "kpis": {
            "total_matches_analysed": len(predictions),
            "total_fixtures_tracked": len(matches),
            "matches_scheduled_today": matches_today,
            "matches_scheduled_tomorrow": matches_tomorrow,
            "matches_scheduled_this_week": matches_this_week,
            "matches_currently_live": matches_live,
            "matches_starting_30m": starting_30m,
            "matches_starting_1h": starting_1h,
            "matches_starting_3h": starting_3h,
            "potential_value_opportunities": len(value_preds),
            "predictions_awaiting_results": len(awaiting),
            "historical_prediction_accuracy_pct": accuracy_pct,
            "audited_matches_count": len(audited),
            "model_performance": {
                "avg_brier_score": round(sum(briers) / len(briers), 4) if briers else None,
                "avg_log_loss": round(sum(lls) / len(lls), 4) if lls else None,
            },
            "risk_exposure": {
                "active_exposure_amount": exposure_amt,
                "active_exposure_pct": exposure_pct,
                "active_orders_count": len(active_orders),
                "queued_for_approval_count": len(queued_orders),
                "kill_switch_active": cfg.kill_switch_active if cfg else False,
            },
            "bankroll": {
                "currency": cfg.currency if cfg else "MZN",
                "initial_bankroll": round(initial_bk, 2),
                "current_bankroll": round(current_bk, 2),
                "net_pnl": net_pnl,
                "roi_pct": roi_pct,
                "execution_mode": cfg.execution_mode if cfg else "AUTONOMOUS_PAPER",
                "bookmaker_name": cfg.bookmaker_name if cfg else "Betway Mozambique",
                "bookmaker_target_url": cfg.bookmaker_target_url if cfg else "",
            },
        },
        "charts": {
            "competitions_breakdown": comp_breakdown,
            "top_ev_candidates": top_ev_chart,
            "bankroll_curve": bankroll_series,
        },
        "scheduler": watching_engine.status_snapshot(),
        "data_sources": workflow_service.collector.source_health,
        "recent_notifications": list(event_bus.recent_notifications)[:15],
    }
