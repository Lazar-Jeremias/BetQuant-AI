"""
Betway Moçambique Dedicated Sportsbook Catalog & Smart AI Bet Slip Router.

Exposes all live & upcoming Betway Mozambique matches, regions/leagues, live scores,
real Betway decimal odds, outcomeId pre-filled deep-links, and 12-agent +EV overlays.
"""

from __future__ import annotations

import json
import re
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.application.workflows.autonomous_workflow import workflow_service
from app.infrastructure.persistence.database import get_db
from app.infrastructure.persistence.orm_models import (
    MatchORM,
    PredictionORM,
    SystemConfigORM,
)


router = APIRouter(prefix="/api/betway", tags=["Betway Moçambique Live Sportsbook"])


def _extract_outcome_id(source_str: str) -> str | None:
    m = re.search(r"outcomeId=(\d+)", source_str or "")
    return m.group(1) if m else None


@router.get("/catalog")
async def get_betway_catalog(
    feed: str = Query(default="ALL", description="ALL | LIVE | HIGHLIGHTS | UPCOMING"),
    sport: str | None = Query(default=None),
    league: str | None = Query(default=None),
    search: str | None = Query(default=None),
    only_betway_source: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    q = db.query(MatchORM)
    if only_betway_source:
        q = q.filter(MatchORM.match_id.like("betway-mz:%"))
    if sport:
        q = q.filter(MatchORM.sport == sport.upper())
    if league:
        q = q.filter(MatchORM.competition == league)

    rows = q.order_by(MatchORM.kickoff_utc.asc()).all()
    preds_map = {p.match_id: p for p in db.query(PredictionORM).all()}
    cfg = db.get(SystemConfigORM, 1)
    base_url = cfg.bookmaker_target_url if cfg else "https://www.betway.co.mz/?btag=P60801-PR1232-CM30410-TS196077"
    currency = cfg.currency if cfg else "MZN"

    items: list[dict[str, Any]] = []
    leagues_count: dict[str, int] = {}
    live_count = 0
    betway_direct_count = 0

    for r in rows:
        if r.status == "FINISHED":
            continue
        is_bw = r.match_id.startswith("betway-mz:")
        if is_bw:
            betway_direct_count += 1
        if r.status == "LIVE":
            live_count += 1

        f_upper = feed.upper()
        if f_upper == "LIVE" and r.status != "LIVE":
            continue
        if f_upper == "HIGHLIGHTS" and "Highlights" not in (r.source or "") and r.status != "LIVE":
            continue
        if f_upper == "UPCOMING" and r.status == "LIVE":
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

        leagues_count[r.competition] = leagues_count.get(r.competition, 0) + 1
        raw_quotes = json.loads(r.odds_json or "[]")
        pred = preds_map.get(r.match_id)
        mp = json.loads(pred.math_prediction_json or "{}") if pred else {}
        eval_mkts = json.loads(pred.evaluated_markets_json or "[]") if pred else []
        ev_by_key = {(em.get("market"), em.get("selection")): em for em in eval_mkts}

        enriched_quotes = []
        for qt in raw_quotes:
            oid = _extract_outcome_id(qt.get("source", ""))
            ev_info = ev_by_key.get((qt.get("market"), qt.get("selection")), {})
            enriched_quotes.append(
                {
                    **qt,
                    "outcome_id": oid,
                    "deeplink_url": qt.get("bookmaker_url") or base_url,
                    "model_probability": ev_info.get("model_probability"),
                    "expected_value": ev_info.get("expected_value"),
                    "is_positive_ev": ev_info.get("is_positive_ev", False),
                    "recommended_stake_amount": ev_info.get("recommended_stake_amount", 0.0),
                    "recommended_stake_pct": ev_info.get("recommended_stake_pct", 0.0),
                }
            )

        items.append(
            {
                "match_id": r.match_id,
                "betway_event_id": r.external_id if is_bw else None,
                "is_betway_direct": is_bw,
                "sport": r.sport,
                "competition": r.competition,
                "country": r.country,
                "home_team": r.home_team,
                "away_team": r.away_team,
                "kickoff_utc": r.kickoff_utc.isoformat() if r.kickoff_utc else None,
                "status": r.status,
                "status_detail": r.status_detail,
                "home_score": r.home_score,
                "away_score": r.away_score,
                "source": r.source,
                "quality_status": r.quality_status,
                "quotes": enriched_quotes,
                "ai_overlay": {
                    "recommendation_code": pred.recommendation_code if pred else "PENDING",
                    "headline": pred.headline if pred else "",
                    "consensus_confidence": pred.consensus_confidence if pred else 0.5,
                    "best_ev": pred.best_ev if pred else 0.0,
                    "p_home_win": mp.get("p_home_win", 0.0),
                    "p_draw": mp.get("p_draw", 0.0),
                    "p_away_win": mp.get("p_away_win", 0.0),
                    "p_over_25": mp.get("p_over_25", 0.0),
                    "p_btts_yes": mp.get("p_btts_yes", 0.0),
                    "expected_home_score": mp.get("expected_home_score", 0.0),
                    "expected_away_score": mp.get("expected_away_score", 0.0),
                },
            }
        )

    top_leagues = [
        {"league": k, "count": v}
        for k, v in sorted(leagues_count.items(), key=lambda item: item[1], reverse=True)
    ]

    return {
        "bookmaker_name": "Betway Moçambique",
        "bookmaker_base_url": base_url,
        "currency": currency,
        "total_events": len(items),
        "betway_direct_events": betway_direct_count,
        "live_events": live_count,
        "leagues": top_leagues,
        "events": items,
    }


@router.get("/smart-tickets")
async def get_smart_crossed_tickets(db: Session = Depends(get_db)) -> dict[str, Any]:
    """
    Generate 3 crossed multi-bet tickets from live Betway MZ markets:
    1. High Probability Anchor Ticket (highest calibrated win probability)
    2. Balanced Probability + Value Cross Ticket
    3. Maximum Mathematical Edge (+EV) Cross Ticket
    """
    cat = await get_betway_catalog(
        feed="ALL",
        sport=None,
        league=None,
        search=None,
        only_betway_source=False,
        db=db,
    )
    cfg = db.get(SystemConfigORM, 1)
    bankroll = cfg.current_bankroll if cfg else 50000.0
    currency = cfg.currency if cfg else "MZN"

    candidates: list[dict[str, Any]] = []
    for ev in cat["events"]:
        if ev.get("status") == "LIVE":
            continue  # Prefer pre-match markets with stable liquidity for multi-tickets
        valid_q = [
            q
            for q in (ev.get("quotes") or [])
            if 1.18 <= float(q.get("decimal_odds", 0)) <= 4.80 and q.get("model_probability")
        ]
        if not valid_q:
            continue
        best_prob_q = max(valid_q, key=lambda x: float(x.get("model_probability") or 0))
        best_ev_q = max(valid_q, key=lambda x: float(x.get("expected_value") or -1))
        candidates.append({"event": ev, "prob_q": best_prob_q, "ev_q": best_ev_q})

    by_prob = sorted(
        candidates,
        key=lambda c: float(c["prob_q"].get("model_probability") or 0),
        reverse=True,
    )
    by_balanced = sorted(
        candidates,
        key=lambda c: (
            0.65 * float(c["prob_q"].get("model_probability") or 0)
            + 0.35 * max(-0.2, float(c["ev_q"].get("expected_value") or 0))
        ),
        reverse=True,
    )
    by_ev = sorted(
        candidates,
        key=lambda c: float(c["ev_q"].get("expected_value") or -1),
        reverse=True,
    )

    def _build_ticket(
        ticket_id: str,
        title: str,
        strategy: str,
        pool: list[dict[str, Any]],
        quote_key: str,
        stake_pct: float,
        exclude_ids: set[str],
    ) -> dict[str, Any]:
        chosen = []
        for item in pool:
            mid = item["event"]["match_id"]
            if mid in exclude_ids and len(pool) > 5:
                continue
            chosen.append((item["event"], item[quote_key]))
            if len(chosen) == 3:
                break
        if len(chosen) < 3:
            for item in pool:
                mid = item["event"]["match_id"]
                if all(mid != e["match_id"] for e, _ in chosen):
                    chosen.append((item["event"], item[quote_key]))
                if len(chosen) == 3:
                    break

        comb_odds = 1.0
        comb_prob = 1.0
        legs = []
        for e_obj, q_obj in chosen:
            odd = float(q_obj["decimal_odds"])
            prob = float(q_obj.get("model_probability") or q_obj.get("implied_probability") or (1.0 / odd))
            comb_odds *= odd
            comb_prob *= prob
            legs.append(
                {
                    "match_id": e_obj["match_id"],
                    "home_team": e_obj["home_team"],
                    "away_team": e_obj["away_team"],
                    "competition": e_obj["competition"],
                    "kickoff_utc": e_obj["kickoff_utc"],
                    "market": q_obj["market"],
                    "selection": q_obj["selection"],
                    "decimal_odds": round(odd, 2),
                    "model_probability": round(prob, 4),
                    "expected_value": round(float(q_obj.get("expected_value") or (prob * odd - 1.0)), 4),
                    "outcome_id": q_obj.get("outcome_id"),
                    "deeplink_url": q_obj.get("deeplink_url"),
                }
            )

        stake = round(bankroll * stake_pct, 0)
        return {
            "ticket_id": ticket_id,
            "title": title,
            "strategy": strategy,
            "legs_count": len(legs),
            "combined_odds": round(comb_odds, 2),
            "combined_probability": round(comb_prob, 4),
            "combined_ev": round((comb_prob * comb_odds) - 1.0, 4),
            "recommended_stake": stake,
            "potential_return": round(stake * comb_odds, 2),
            "currency": currency,
            "legs": legs,
        }

    t1 = _build_ticket(
        "TICKET_HIGH_PROB",
        "Bilhete 1 — Maior Probabilidade (Conservador)",
        "Seleciona os 3 jogos com maior probabilidade matemática calibrada e menor variância.",
        by_prob,
        "prob_q",
        0.02,
        set(),
    )
    used_t1 = {lg["match_id"] for lg in t1["legs"][:2]}
    t2 = _build_ticket(
        "TICKET_BALANCED_CROSS",
        "Bilhete 2 — Cruzamento Equilibrado (Probabilidade + Valor)",
        "Cruza âncora estatística com seleções de odd intermédia e boa relação risco/retorno.",
        by_balanced,
        "prob_q",
        0.015,
        used_t1,
    )
    used_t2 = {lg["match_id"] for lg in t2["legs"][:2]}
    t3 = _build_ticket(
        "TICKET_MAX_EV",
        "Bilhete 3 — Máxima Vantagem Matemática (+EV Alpha)",
        "Cruza as 3 cotações onde a odd da Betway MZ paga acima do risco estimado pelos 12 agentes.",
        by_ev,
        "ev_q",
        0.01,
        used_t2,
    )

    return {
        "currency": currency,
        "bankroll": bankroll,
        "tickets": [t1, t2, t3],
    }

