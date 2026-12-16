"""Sports Fixture Centre Router — Multi-sport filtering, stats, odds history & match details."""

from __future__ import annotations

from datetime import timedelta, timezone
import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.domain.entities.models import MatchStatus, utc_now
from app.infrastructure.persistence.database import get_db
from app.infrastructure.persistence.orm_models import (
    MatchORM,
    OddsHistoryORM,
    PredictionORM,
    SystemConfigORM,
)


router = APIRouter(prefix="/api/fixtures", tags=["Fixtures"])


def _serialize_fixture(
    m: MatchORM,
    pred: PredictionORM | None,
    bookmaker_url: str,
) -> dict[str, Any]:
    now = utc_now()
    ko = m.kickoff_utc if m.kickoff_utc.tzinfo else m.kickoff_utc.replace(tzinfo=timezone.utc)
    mins_until = round((ko - now).total_seconds() / 60.0, 1)

    if m.status == MatchStatus.LIVE.value:
        countdown_badge = "MATCH LIVE"
    elif m.status == MatchStatus.FINISHED.value:
        countdown_badge = "MATCH FINISHED"
    elif 0 <= mins_until <= 5:
        countdown_badge = "MATCH STARTING IN 5 MINUTES"
    elif 0 <= mins_until <= 15:
        countdown_badge = "MATCH STARTING IN 15 MINUTES"
    elif 0 <= mins_until <= 30:
        countdown_badge = "MATCH STARTING IN 30 MINUTES"
    elif mins_until > 0:
        countdown_badge = f"In {int(mins_until // 60)}h {int(mins_until % 60)}m"
    else:
        countdown_badge = m.status

    return {
        "match_id": m.match_id,
        "external_id": m.external_id,
        "sport": m.sport,
        "competition": m.competition,
        "competition_code": m.competition_code,
        "country": m.country,
        "home_team": m.home_team,
        "away_team": m.away_team,
        "kickoff_utc": ko.isoformat(),
        "minutes_to_kickoff": mins_until,
        "countdown_badge": countdown_badge,
        "status": m.status,
        "status_detail": m.status_detail,
        "home_score": m.home_score,
        "away_score": m.away_score,
        "venue": m.venue,
        "home_stats": json.loads(m.home_stats_json or "{}"),
        "away_stats": json.loads(m.away_stats_json or "{}"),
        "odds_quotes": json.loads(m.odds_json or "[]"),
        "provenance": {
            "source": m.source,
            "quality_status": m.quality_status,
            "collected_at": m.collected_at.isoformat() if m.collected_at else None,
            "last_updated": m.last_updated.isoformat() if m.last_updated else None,
        },
        "bookmaker_target_url": bookmaker_url,
        "prediction_summary": (
            {
                "recommendation_code": pred.recommendation_code,
                "headline": pred.headline,
                "consensus_confidence": pred.consensus_confidence,
                "best_ev": pred.best_ev,
                "math_prediction": json.loads(pred.math_prediction_json or "{}"),
                "best_opportunity": json.loads(pred.best_opportunity_json or "null"),
            }
            if pred
            else None
        ),
    }


@router.get("")
def list_fixtures(
    sport: str | None = Query(default=None),
    competition: str | None = Query(default=None),
    country: str | None = Query(default=None),
    status: str | None = Query(default=None),
    window: str | None = Query(default=None, description="live | today | tomorrow | week | starting_soon | finished"),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    q = db.query(MatchORM)
    if sport:
        q = q.filter(MatchORM.sport == sport.upper())
    if competition:
        q = q.filter(MatchORM.competition == competition)
    if country:
        q = q.filter(MatchORM.country == country)
    if status:
        q = q.filter(MatchORM.status == status.upper())

    rows = q.order_by(MatchORM.kickoff_utc.asc()).all()
    now = utc_now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    tomorrow_start = today_start + timedelta(days=1)
    day_after = today_start + timedelta(days=2)
    week_end = today_start + timedelta(days=7)

    filtered: list[MatchORM] = []
    for r in rows:
        ko = r.kickoff_utc if r.kickoff_utc.tzinfo else r.kickoff_utc.replace(tzinfo=timezone.utc)
        mins = (ko - now).total_seconds() / 60.0
        if window == "live" and r.status != MatchStatus.LIVE.value:
            continue
        if window == "today" and not (today_start <= ko < tomorrow_start):
            continue
        if window == "tomorrow" and not (tomorrow_start <= ko < day_after):
            continue
        if window == "week" and not (today_start <= ko <= week_end):
            continue
        if window == "starting_soon" and not (0 <= mins <= 180 and r.status != MatchStatus.FINISHED.value):
            continue
        if window == "finished" and r.status != MatchStatus.FINISHED.value:
            continue
        if search:
            term = search.lower()
            if (
                term not in r.home_team.lower()
                and term not in r.away_team.lower()
                and term not in r.competition.lower()
                and term not in r.country.lower()
            ):
                continue
        filtered.append(r)

    preds_map = {p.match_id: p for p in db.query(PredictionORM).all()}
    cfg = db.get(SystemConfigORM, 1)
    bm_url = cfg.bookmaker_target_url if cfg else ""

    all_Competitions = sorted({r.competition for r in rows})
    all_countries = sorted({r.country for r in rows})

    return {
        "count": len(filtered),
        "filters": {
            "competitions": all_Competitions,
            "countries": all_countries,
            "sports": ["FOOTBALL", "BASKETBALL", "TENNIS"],
        },
        "fixtures": [_serialize_fixture(r, preds_map.get(r.match_id), bm_url) for r in filtered],
    }


@router.get("/{match_id}")
def get_fixture_detail(match_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    m = db.get(MatchORM, match_id)
    if m is None:
        raise HTTPException(status_code=404, detail=f"Match '{match_id}' not found.")

    pred = db.get(PredictionORM, match_id)
    cfg = db.get(SystemConfigORM, 1)
    bm_url = cfg.bookmaker_target_url if cfg else ""

    odds_hist = (
        db.query(OddsHistoryORM)
        .filter(OddsHistoryORM.match_id == match_id)
        .order_by(OddsHistoryORM.recorded_at.asc())
        .all()
    )

    detail = _serialize_fixture(m, pred, bm_url)
    detail["h2h_records"] = json.loads(m.h2h_json or "[]")
    detail["odds_history"] = [
        {
            "bookmaker": h.bookmaker,
            "market": h.market,
            "selection": h.selection,
            "decimal_odds": h.decimal_odds,
            "open_decimal_odds": h.open_decimal_odds,
            "implied_probability": h.implied_probability,
            "movement_pct": h.movement_pct,
            "source": h.source,
            "recorded_at": h.recorded_at.isoformat() if h.recorded_at else None,
        }
        for h in odds_hist
    ]
    if pred:
        detail["full_decision_report"] = {
            "match_id": pred.match_id,
            "recommendation_code": pred.recommendation_code,
            "headline": pred.headline,
            "consensus_confidence": pred.consensus_confidence,
            "best_ev": pred.best_ev,
            "math_prediction": json.loads(pred.math_prediction_json or "{}"),
            "best_opportunity": json.loads(pred.best_opportunity_json or "null"),
            "evaluated_markets": json.loads(pred.evaluated_markets_json or "[]"),
            "risk_assessment": json.loads(pred.risk_assessment_json or "{}"),
            "agent_reports": json.loads(pred.agent_reports_json or "[]"),
            "conflicts_identified": json.loads(pred.conflicts_json or "[]"),
            "missing_information": json.loads(pred.missing_info_json or "[]"),
            "supporting_evidence": json.loads(pred.supporting_evidence_json or "[]"),
            "is_audited": pred.is_audited,
            "actual_outcome": pred.actual_outcome,
            "brier_score": pred.brier_score,
            "log_loss": pred.log_loss,
            "generated_at": pred.generated_at.isoformat() if pred.generated_at else None,
        }
    else:
        detail["full_decision_report"] = None

    return detail
