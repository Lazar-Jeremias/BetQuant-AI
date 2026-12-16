"""
Unit & Integration Test Suite for BetQuant AI Platform.

Covers:
1. Quantitative Engine (Poisson, Dixon-Coles, Bayesian shrinkage, Power margin stripping, EV)
2. Conservative Risk Engine (Fractional Kelly, Stop-Loss circuit breakers, Kill-Switch)
3. Chronological Backtesting Engine (Leak-free walk-forward simulation, Brier & Log Loss)
4. 12-Agent Multi-Agent Orchestrator (VALUE_OPPORTUNITY vs NO_BET consensus)
5. FastAPI Presentation & Admin Control Plane endpoints
"""

from __future__ import annotations

from datetime import timedelta
from fastapi.testclient import TestClient

from app.application.agents.specialized_agents import MultiAgentOrchestrator
from app.domain.entities.models import (
    DataProvenance,
    DataQualityStatus,
    MatchEntity,
    MatchStatus,
    OddsQuote,
    RiskLevel,
    SportType,
    TeamStatsSnapshot,
    utc_now,
)
from app.domain.services.backtesting_engine import (
    ChronologicalBacktester,
    HistoricalMatchSample,
)
from app.domain.services.quantitative_engine import (
    QuantitativeEngine,
    american_to_decimal,
    strip_bookmaker_margin_power,
)
from app.domain.services.risk_engine import (
    BankrollState,
    ConservativeRiskEngine,
    RiskPolicyConfig,
)
from app.main import app


def _make_sample_match(with_value_odds: bool = True) -> MatchEntity:
    now = utc_now()
    quotes = []
    if with_value_odds:
        quotes = [
            OddsQuote(bookmaker="Betway Mozambique", market="1X2", selection="HOME", decimal_odds=2.35, open_decimal_odds=2.40),
            OddsQuote(bookmaker="Betway Mozambique", market="1X2", selection="DRAW", decimal_odds=3.40, open_decimal_odds=3.35),
            OddsQuote(bookmaker="Betway Mozambique", market="1X2", selection="AWAY", decimal_odds=3.10, open_decimal_odds=3.00),
        ]
    return MatchEntity(
        match_id="eng.1:test-101",
        external_id="test-101",
        sport=SportType.FOOTBALL,
        competition="Premier League",
        competition_code="eng.1",
        country="England",
        home_team="Arsenal",
        away_team="Brentford",
        kickoff_utc=now + timedelta(hours=4),
        status=MatchStatus.SCHEDULED,
        provenance=DataProvenance(
            source="UnitTestFeed",
            collected_at=now,
            match_identifier="eng.1:test-101",
            quality_status=DataQualityStatus.VERIFIED,
            last_updated=now,
        ),
        home_stats=TeamStatsSnapshot(
            team_id="1",
            team_name="Arsenal",
            played=16,
            wins=11,
            draws=4,
            losses=1,
            goals_for=32,
            goals_against=13,
            points=37,
            league_position=1,
            recent_form="WWWDW",
            elo_rating=1670.0,
        ),
        away_stats=TeamStatsSnapshot(
            team_id="2",
            team_name="Brentford",
            played=16,
            wins=5,
            draws=4,
            losses=7,
            goals_for=20,
            goals_against=26,
            points=19,
            league_position=13,
            recent_form="LDWLL",
            elo_rating=1475.0,
        ),
        odds_quotes=quotes,
    )


def test_american_to_decimal_and_margin_stripping() -> None:
    assert american_to_decimal("+200") == 3.0
    assert american_to_decimal("-200") == 1.5
    assert american_to_decimal("EVEN") == 2.0

    fair_probs, margin = strip_bookmaker_margin_power([1.91, 1.91])
    assert margin > 0.04
    assert abs(sum(fair_probs) - 1.0) < 1e-6
    assert abs(fair_probs[0] - 0.5) < 1e-4


def test_quantitative_dixon_coles_probabilities() -> None:
    engine = QuantitativeEngine()
    match = _make_sample_match()
    pred = engine.predict_match(match)

    total_1x2 = pred.p_home_win + pred.p_draw + pred.p_away_win
    assert abs(total_1x2 - 1.0) < 1e-3
    assert pred.p_home_win > pred.p_away_win
    assert pred.p_over_05 > pred.p_over_15 > pred.p_over_25 > pred.p_over_35
    assert abs((pred.p_btts_yes + pred.p_btts_no) - 1.0) < 1e-3
    assert len(pred.top_exact_scores) == 6


def test_conservative_risk_engine_circuit_breakers() -> None:
    q_engine = QuantitativeEngine()
    r_engine = ConservativeRiskEngine()
    match = _make_sample_match(with_value_odds=True)
    pred = q_engine.predict_match(match)
    opps = q_engine.evaluate_market_value(match, pred, bankroll=50000.0)
    best = opps[0]
    assert best.is_positive_ev

    policy = RiskPolicyConfig(kelly_fraction=0.25, max_stake_pct=0.03)
    healthy_state = BankrollState(current_bankroll=50000.0, initial_bankroll=50000.0)
    res_ok = r_engine.evaluate(best, healthy_state, policy)
    assert res_ok.approved is True
    assert 0 < res_ok.recommended_stake_pct <= 0.03

    # Kill-switch must block immediately
    ks_state = BankrollState(current_bankroll=50000.0, initial_bankroll=50000.0, kill_switch_active=True)
    res_ks = r_engine.evaluate(best, ks_state, policy)
    assert res_ks.approved is False
    assert res_ks.risk_level == RiskLevel.BLOCKED

    # Daily stop-loss must block
    sl_state = BankrollState(
        current_bankroll=45000.0,
        initial_bankroll=50000.0,
        daily_realized_pnl=-5000.0,  # -10% <= -8% cap
    )
    res_sl = r_engine.evaluate(best, sl_state, policy)
    assert res_sl.approved is False


def test_multi_agent_orchestrator_value_and_no_bet() -> None:
    orch = MultiAgentOrchestrator()
    state = BankrollState(current_bankroll=50000.0, initial_bankroll=50000.0)
    policy = RiskPolicyConfig()

    value_match = _make_sample_match(with_value_odds=True)
    rep_val = orch.analyze_match(value_match, state, policy, "https://www.betway.co.mz/")
    assert rep_val.recommendation_code == "VALUE_OPPORTUNITY"
    assert len(rep_val.agent_reports) == 11

    no_odds_match = _make_sample_match(with_value_odds=False)
    rep_nobet = orch.analyze_match(no_odds_match, state, policy, "https://www.betway.co.mz/")
    assert rep_nobet.recommendation_code == "NO_BET"
    assert "NO BET" in rep_nobet.headline


def test_chronological_backtester_no_leakage() -> None:
    samples = [
        HistoricalMatchSample(
            match_id=f"m-{i}",
            kickoff_utc=f"2026-11-{(i % 28) + 1:02d}T15:00:00Z",
            competition="Premier League",
            home_team="Team A" if i % 2 == 0 else "Team B",
            away_team="Team C" if i % 2 == 0 else "Team A",
            home_goals=2 if i % 2 == 0 else 1,
            away_goals=1,
            odds_home=2.05,
            odds_draw=3.40,
            odds_away=3.60,
        )
        for i in range(20)
    ]
    bt = ChronologicalBacktester()
    res = bt.run_backtest(samples, initial_bankroll=50000.0, warmup_matches=6)
    assert res["out_of_sample_evaluated"] == 14
    assert res["brier_score"] is not None
    assert "quarter_kelly" in res["strategies"]


def test_fastapi_endpoints() -> None:
    with TestClient(app) as client:
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["status"] == "OK"

        ov = client.get("/api/dashboard/overview")
        assert ov.status_code == 200
        assert "kpis" in ov.json()

        ag = client.get("/api/agents")
        assert ag.status_code == 200
        assert len(ag.json()["agents"]) == 12

        adm = client.get("/api/admin/overview")
        assert adm.status_code == 200
        assert adm.json()["config"]["currency"] == "MZN"

        bw = client.get("/api/betway/catalog")
        assert bw.status_code == 200
        assert bw.json()["bookmaker_name"] == "Betway Moçambique"

        st = client.get("/api/betway/smart-tickets")
        assert st.status_code == 200
        assert len(st.json()["tickets"]) == 3


