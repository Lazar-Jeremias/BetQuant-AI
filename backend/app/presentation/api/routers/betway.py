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
        if (
            "esoccer" in (r.country or "").lower()
            or "esoccer" in (r.competition or "").lower()
            or "simulated" in (r.competition or "").lower()
        ):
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
    Select Top 5 Real Potential Winners on Betway MZ and cross them into 3 Ready Tickets:
    - Ticket 1: Top 3 Strongest Favorites (#1 + #2 + #3)
    - Ticket 2: Crossed Combo A (#1 + #2 + #4 + #5)
    - Ticket 3: Crossed Combo B (#1 + #3 + #4 + #5)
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
            continue
        reg_low = str(ev.get("country") or "").lower()
        comp_low = str(ev.get("competition") or "").lower()
        if "esoccer" in reg_low or "esoccer" in comp_low or "(" in str(ev.get("home_team") or ""):
            continue
        valid_q = [
            q
            for q in (ev.get("quotes") or [])
            if q.get("market") in ("1X2", "MONEYLINE")
            and 1.14 <= float(q.get("decimal_odds", 0)) <= 2.15
        ]
        if not valid_q:
            continue
        best_q = min(valid_q, key=lambda x: float(x.get("decimal_odds", 99)))
        prob = float(best_q.get("model_probability") or best_q.get("implied_probability") or (1.0 / float(best_q["decimal_odds"])))
        is_highlight = 0.08 if "Highlights" in str(ev.get("source") or "") else 0.0
        candidates.append({"score": prob + is_highlight, "prob": prob, "event": ev, "quote": best_q})

    candidates.sort(key=lambda c: c["score"], reverse=True)
    top5 = candidates[:5]

    def _make_crossed_ticket(
        ticket_id: str,
        title: str,
        strategy: str,
        indices: list[int],
        stake_pct: float,
    ) -> dict[str, Any]:
        picked = [top5[i] for i in indices if i < len(top5)]
        comb_odds = 1.0
        comb_prob = 1.0
        legs = []
        for idx_rank, item in zip(indices, picked):
            e_obj = item["event"]
            q_obj = item["quote"]
            odd = float(q_obj["decimal_odds"])
            prob = float(item["prob"])
            comb_odds *= odd
            comb_prob *= prob
            legs.append(
                {
                    "rank": idx_rank + 1,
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
        stake = max(100.0, round(bankroll * stake_pct, 0))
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

    top5_summary = [
        {
            "rank": i + 1,
            "match_id": c["event"]["match_id"],
            "home_team": c["event"]["home_team"],
            "away_team": c["event"]["away_team"],
            "competition": c["event"]["competition"],
            "selection": c["quote"]["selection"],
            "winner_name": (
                c["event"]["home_team"]
                if c["quote"]["selection"] == "HOME"
                else (c["event"]["away_team"] if c["quote"]["selection"] == "AWAY" else "Empate")
            ),
            "decimal_odds": round(float(c["quote"]["decimal_odds"]), 2),
            "probability_pct": round(float(c["prob"]) * 100.0, 1),
            "deeplink_url": c["quote"].get("deeplink_url"),
        }
        for i, c in enumerate(top5)
    ]

    t1 = _make_crossed_ticket(
        "TICKET_1_BASE",
        "Bilhete 1 — Mais Seguro (Vencedores #1 + #2 + #3)",
        "Junta os 3 favoritos mais fortes do Top 5. Maior probabilidade de bater.",
        [0, 1, 2],
        0.02,
    )
    t2 = _make_crossed_ticket(
        "TICKET_2_CROSS_A",
        "Bilhete 2 — Cruzado A (Vencedores #1 + #2 + #4 + #5)",
        "Protege caso o Jogo #3 falhe, multiplicando a odd com os Jogos #4 e #5.",
        [0, 1, 3, 4],
        0.015,
    )
    t3 = _make_crossed_ticket(
        "TICKET_3_CROSS_B",
        "Bilhete 3 — Cruzado B (Vencedores #1 + #3 + #4 + #5)",
        "Protege caso o Jogo #2 falhe, cruzando o favorito #1 com #3, #4 e #5.",
        [0, 2, 3, 4],
        0.015,
    )

    return {
        "currency": currency,
        "bankroll": bankroll,
        "top5_winners": top5_summary,
        "tickets": [t1, t2, t3],
    }

