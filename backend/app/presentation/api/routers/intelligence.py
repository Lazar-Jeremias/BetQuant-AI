"""
Intelligence, Value Finder, Betway Mozambique Odds Comparison, Auditor & Simulation Lab Router.
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.application.workflows.autonomous_workflow import workflow_service
from app.domain.entities.models import OrderStatus
from app.infrastructure.persistence.database import get_db
from app.infrastructure.persistence.orm_models import (
    ExecutionOrderORM,
    PredictionORM,
    SystemConfigORM,
)


router = APIRouter(prefix="/api/intelligence", tags=["Intelligence & Analytics"])


class ManualOddsInput(BaseModel):
    match_id: str
    market: str = Field(default="1X2", examples=["1X2", "OVER_UNDER_2.5", "BTTS", "MONEYLINE"])
    selection: str = Field(default="HOME", examples=["HOME", "DRAW", "AWAY", "OVER_2.5", "UNDER_2.5"])
    decimal_odds: float = Field(gt=1.01, le=200.0)
    bookmaker: str = Field(default="Betway Mozambique")


class BacktestRequest(BaseModel):
    days_back: int = Field(default=35, ge=7, le=120)
    initial_bankroll: float = Field(default=50000.0, gt=100.0)
    min_ev: float = Field(default=0.03, ge=0.0, le=0.50)


@router.get("/predictions")
def list_predictions(
    only_upcoming: bool = True,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    q = db.query(PredictionORM)
    if only_upcoming:
        q = q.filter(PredictionORM.is_audited.is_(False))
    rows = q.order_by(PredictionORM.best_ev.desc(), PredictionORM.kickoff_utc.asc()).all()
    cfg = db.get(SystemConfigORM, 1)
    bm_url = cfg.bookmaker_target_url if cfg else ""

    items = []
    for r in rows:
        items.append(
            {
                "match_id": r.match_id,
                "home_team": r.home_team,
                "away_team": r.away_team,
                "competition": r.competition,
                "kickoff_utc": r.kickoff_utc.isoformat() if r.kickoff_utc else None,
                "recommendation_code": r.recommendation_code,
                "headline": r.headline,
                "consensus_confidence": r.consensus_confidence,
                "best_ev": r.best_ev,
                "math_prediction": json.loads(r.math_prediction_json or "{}"),
                "best_opportunity": json.loads(r.best_opportunity_json or "null"),
                "evaluated_markets": json.loads(r.evaluated_markets_json or "[]"),
                "risk_assessment": json.loads(r.risk_assessment_json or "{}"),
                "agent_reports": json.loads(r.agent_reports_json or "[]"),
                "conflicts_identified": json.loads(r.conflicts_json or "[]"),
                "missing_information": json.loads(r.missing_info_json or "[]"),
                "supporting_evidence": json.loads(r.supporting_evidence_json or "[]"),
                "bookmaker_target_url": bm_url,
                "generated_at": r.generated_at.isoformat() if r.generated_at else None,
            }
        )
    return {"count": len(items), "predictions": items}


@router.get("/value-opportunities")
def list_value_opportunities(
    include_all_priced: bool = False,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    rows = (
        db.query(PredictionORM)
        .filter(PredictionORM.is_audited.is_(False))
        .order_by(PredictionORM.best_ev.desc())
        .all()
    )
    cfg = db.get(SystemConfigORM, 1)
    bm_url = cfg.bookmaker_target_url if cfg else ""
    currency = cfg.currency if cfg else "MZN"

    opportunities: list[dict[str, Any]] = []
    for r in rows:
        mkts = json.loads(r.evaluated_markets_json or "[]")
        risk = json.loads(r.risk_assessment_json or "{}")
        for mkt in mkts:
            if not include_all_priced and not mkt.get("is_positive_ev"):
                continue
            opportunities.append(
                {
                    "match_id": r.match_id,
                    "home_team": r.home_team,
                    "away_team": r.away_team,
                    "competition": r.competition,
                    "kickoff_utc": r.kickoff_utc.isoformat() if r.kickoff_utc else None,
                    "recommendation_code": r.recommendation_code,
                    "consensus_confidence": r.consensus_confidence,
                    "risk_approved": risk.get("approved", False),
                    "currency": currency,
                    "betway_review_url": mkt.get("bookmaker_url") or bm_url,
                    **mkt,
                }
            )

    opportunities.sort(key=lambda x: x.get("expected_value", -1.0), reverse=True)
    return {
        "count": len(opportunities),
        "bookmaker_name": cfg.bookmaker_name if cfg else "Betway Mozambique",
        "bookmaker_target_url": bm_url,
        "currency": currency,
        "opportunities": opportunities,
    }


@router.post("/manual-odds")
def submit_manual_betway_odds(
    payload: ManualOddsInput,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        return workflow_service.inject_manual_betway_odds(
            db=db,
            match_id=payload.match_id,
            market=payload.market.upper(),
            selection=payload.selection.upper(),
            decimal_odds=payload.decimal_odds,
            bookmaker=payload.bookmaker,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/performance")
def get_historical_performance(db: Session = Depends(get_db)) -> dict[str, Any]:
    audited = (
        db.query(PredictionORM)
        .filter(PredictionORM.is_audited.is_(True))
        .order_by(PredictionORM.kickoff_utc.desc())
        .all()
    )
    orders = (
        db.query(ExecutionOrderORM)
        .order_by(ExecutionOrderORM.created_at.desc())
        .all()
    )
    cfg = db.get(SystemConfigORM, 1)

    briers = [p.brier_score for p in audited if p.brier_score is not None]
    lls = [p.log_loss for p in audited if p.log_loss is not None]
    wins_pred = [p for p in audited if p.top_pick_correct]

    settled = [
        o for o in orders if o.status in (OrderStatus.SETTLED_WON.value, OrderStatus.SETTLED_LOST.value)
    ]
    won_orders = [o for o in settled if o.status == OrderStatus.SETTLED_WON.value]
    total_staked = sum(o.stake_amount for o in settled)
    realized_pnl = sum(o.realized_pnl for o in settled)

    return {
        "metrics": {
            "audited_predictions_count": len(audited),
            "top_outcome_accuracy_pct": round((len(wins_pred) / len(audited)) * 100.0, 2) if audited else None,
            "avg_brier_score": round(sum(briers) / len(briers), 4) if briers else None,
            "avg_log_loss": round(sum(lls) / len(lls), 4) if lls else None,
            "settled_orders_count": len(settled),
            "order_win_rate_pct": round((len(won_orders) / len(settled)) * 100.0, 2) if settled else None,
            "realized_pnl": round(realized_pnl, 2),
            "roi_pct": round((realized_pnl / total_staked) * 100.0, 2) if total_staked > 0 else 0.0,
            "currency": cfg.currency if cfg else "MZN",
        },
        "audited_predictions": [
            {
                "match_id": p.match_id,
                "home_team": p.home_team,
                "away_team": p.away_team,
                "competition": p.competition,
                "kickoff_utc": p.kickoff_utc.isoformat() if p.kickoff_utc else None,
                "actual_outcome": p.actual_outcome,
                "brier_score": p.brier_score,
                "log_loss": p.log_loss,
                "top_pick_correct": p.top_pick_correct,
                "math_prediction": json.loads(p.math_prediction_json or "{}"),
            }
            for p in audited[:60]
        ],
    }


@router.post("/backtest")
async def run_backtest_simulation(payload: BacktestRequest) -> dict[str, Any]:
    return await workflow_service.run_historical_backtest(
        days_back=payload.days_back,
        initial_bankroll=payload.initial_bankroll,
        min_ev=payload.min_ev,
    )
