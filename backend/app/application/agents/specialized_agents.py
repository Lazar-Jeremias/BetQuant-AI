"""
Multi-Agent Quantitative Sports Intelligence Engine.

Implements 12 specialized agents communicating over a shared AnalysisBlackboard.
Agents cross-examine statistical models, recent form, H2H history, lineup certainty,
odds movement, value pricing, and risk constraints before Chief Intelligence Agent
synthesizes a transparent MatchDecisionReport (allowing NO_BET whenever evidence
is insufficient or conflicting).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timezone
import time
from typing import Any

from app.domain.entities.models import (
    AgentExecutionReport,
    AgentStatus,
    DataQualityStatus,
    MatchDecisionReport,
    MatchEntity,
    MathematicalPrediction,
    RiskAssessmentResult,
    RiskLevel,
    SportType,
    ValueOpportunity,
    utc_now,
)
from app.domain.services.quantitative_engine import QuantitativeEngine
from app.domain.services.risk_engine import (
    BankrollState,
    ConservativeRiskEngine,
    RiskPolicyConfig,
)


AGENT_SPECIFICATIONS: list[dict[str, str]] = [
    {
        "agent_id": "chief_intelligence",
        "agent_name": "Chief Intelligence Agent",
        "role": "Coordinates all agents, resolves analytical conflicts & issues final decision report.",
    },
    {
        "agent_id": "web_data_fixture",
        "agent_name": "Web Data & Fixture Agent",
        "role": "Verifies multi-source fixture provenance, countdown window & data completeness.",
    },
    {
        "agent_id": "historical_data",
        "agent_name": "Historical Intelligence Agent",
        "role": "Evaluates H2H encounters & seasonal sample depth with recency decay.",
    },
    {
        "agent_id": "team_performance",
        "agent_name": "Team Performance Agent",
        "role": "Evaluates recent W/D/L form, scoring efficiency, defensive stability & Elo differential.",
    },
    {
        "agent_id": "player_intelligence",
        "agent_name": "Player Intelligence Agent",
        "role": "Checks official lineup confirmation & documented injuries without assuming unconfirmed XI.",
    },
    {
        "agent_id": "mathematical_analysis",
        "agent_name": "Mathematical Analysis Agent",
        "role": "Executes Empirical Bayes, Poisson, Dixon-Coles & 10,000-trial Monte Carlo models.",
    },
    {
        "agent_id": "match_outcome",
        "agent_name": "Match Outcome Agent",
        "role": "Evaluates 1X2 / Moneyline separation, draw compression & model consensus.",
    },
    {
        "agent_id": "goals_intelligence",
        "agent_name": "Goals & First-Goal Agent",
        "role": "Analyses Over/Under 0.5–3.5, BTTS, 1st/2nd Half goals, First Goal & Exact Score matrix.",
    },
    {
        "agent_id": "odds_intelligence",
        "agent_name": "Odds Intelligence Agent",
        "role": "Strips bookmaker overround (Power method) & detects opening-to-current steam/drift.",
    },
    {
        "agent_id": "value_betting",
        "agent_name": "Value Betting Agent",
        "role": "Identifies positive Expected Value (+EV) markets where model edge exceeds threshold.",
    },
    {
        "agent_id": "risk_management",
        "agent_name": "Risk Management Agent",
        "role": "Enforces Fractional Kelly sizing, exposure limits & stop-loss circuit breakers.",
    },
    {
        "agent_id": "performance_auditor",
        "agent_name": "Performance Auditor Agent",
        "role": "Audits historical predictions (Brier Score, Log Loss, Calibration) & settles completed bets.",
    },
]


@dataclass
class AnalysisBlackboard:
    """Shared memory allowing agents to inspect and challenge peer conclusions."""

    match: MatchEntity
    bankroll_state: BankrollState
    risk_policy: RiskPolicyConfig
    bookmaker_url: str
    math_prediction: MathematicalPrediction | None = None
    opportunities: list[ValueOpportunity] = field(default_factory=list)
    best_opportunity: ValueOpportunity | None = None
    risk_result: RiskAssessmentResult | None = None
    reports: list[AgentExecutionReport] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    missing_info: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    form_edge_side: str | None = None  # "HOME", "AWAY", or "NEUTRAL"
    steam_against_best_pick: bool = False


class MultiAgentOrchestrator:
    """Orchestrates the specialized agent team for transparent match decision-making."""

    def __init__(
        self,
        quant_engine: QuantitativeEngine | None = None,
        risk_engine: ConservativeRiskEngine | None = None,
    ) -> None:
        self.quant_engine = quant_engine or QuantitativeEngine()
        self.risk_engine = risk_engine or ConservativeRiskEngine()

    def analyze_match(
        self,
        match: MatchEntity,
        bankroll_state: BankrollState,
        risk_policy: RiskPolicyConfig,
        bookmaker_url: str,
        enabled_agents: set[str] | None = None,
    ) -> MatchDecisionReport:
        active = enabled_agents if enabled_agents is not None else {
            spec["agent_id"] for spec in AGENT_SPECIFICATIONS
        }
        board = AnalysisBlackboard(
            match=match,
            bankroll_state=bankroll_state,
            risk_policy=risk_policy,
            bookmaker_url=bookmaker_url,
        )

        # 1. Web Data & Fixture Agent
        self._run_step("web_data_fixture", active, board, self._agent_web_data)
        # 2. Historical Intelligence Agent
        self._run_step("historical_data", active, board, self._agent_historical)
        # 3. Team Performance Agent
        self._run_step("team_performance", active, board, self._agent_team_performance)
        # 4. Player Intelligence Agent
        self._run_step("player_intelligence", active, board, self._agent_player_intel)
        # 5. Mathematical Analysis Agent (Core quantitative engine)
        self._run_step("mathematical_analysis", active, board, self._agent_math, mandatory=True)
        # 6. Match Outcome Agent
        self._run_step("match_outcome", active, board, self._agent_match_outcome)
        # 7. Goals & First-Goal Intelligence Agent
        self._run_step("goals_intelligence", active, board, self._agent_goals)
        # 8. Odds Intelligence Agent
        self._run_step("odds_intelligence", active, board, self._agent_odds)
        # 9. Value Betting Agent
        self._run_step("value_betting", active, board, self._agent_value)
        # 10. Risk Management Agent (Mandatory safety gate)
        self._run_step("risk_management", active, board, self._agent_risk, mandatory=True)
        # 11. Chief Intelligence & Final Decision Synthesis
        return self._synthesize_final_decision(board)

    def _run_step(
        self,
        agent_id: str,
        active: set[str],
        board: AnalysisBlackboard,
        fn: Any,
        mandatory: bool = False,
    ) -> None:
        spec = next(s for s in AGENT_SPECIFICATIONS if s["agent_id"] == agent_id)
        if not mandatory and agent_id not in active:
            board.reports.append(
                AgentExecutionReport(
                    agent_id=agent_id,
                    agent_name=spec["agent_name"],
                    role=spec["role"],
                    status=AgentStatus.DISABLED,
                    summary="Agent deactivated by operator in Agent Control Centre.",
                )
            )
            return

        t0 = time.perf_counter()
        try:
            summary, metrics, warnings, missing = fn(board)
            elapsed = round((time.perf_counter() - t0) * 1000.0, 2)
            for m_item in missing:
                if m_item not in board.missing_info:
                    board.missing_info.append(m_item)
            board.reports.append(
                AgentExecutionReport(
                    agent_id=agent_id,
                    agent_name=spec["agent_name"],
                    role=spec["role"],
                    status=AgentStatus.COMPLETED,
                    summary=summary,
                    metrics=metrics,
                    warnings=warnings,
                    missing_information=missing,
                    execution_ms=elapsed,
                )
            )
        except Exception as exc:
            elapsed = round((time.perf_counter() - t0) * 1000.0, 2)
            board.reports.append(
                AgentExecutionReport(
                    agent_id=agent_id,
                    agent_name=spec["agent_name"],
                    role=spec["role"],
                    status=AgentStatus.ERROR,
                    summary=f"Execution error: {exc}",
                    warnings=[str(exc)],
                    execution_ms=elapsed,
                )
            )

    def _agent_web_data(self, board: AnalysisBlackboard) -> tuple[str, dict[str, Any], list[str], list[str]]:
        m = board.match
        now = utc_now()
        kickoff = m.kickoff_utc if m.kickoff_utc.tzinfo else m.kickoff_utc.replace(tzinfo=timezone.utc)
        mins_to_kickoff = round((kickoff - now).total_seconds() / 60.0, 1)
        missing: list[str] = []
        warnings: list[str] = list(m.provenance.notes)
        if not m.odds_quotes:
            missing.append("Live bookmaker market quotes unavailable in public feed.")
        if not m.venue:
            missing.append("Official stadium/venue metadata not published.")

        summary = (
            f"Verified {m.sport.value} fixture ({m.competition}) from {m.provenance.source}. "
            f"Quality={m.provenance.quality_status.value}, Kickoff in {mins_to_kickoff:.0f} min, "
            f"Quotes={len(m.odds_quotes)}."
        )
        return (
            summary,
            {
                "source": m.provenance.source,
                "quality": m.provenance.quality_status.value,
                "minutes_to_kickoff": mins_to_kickoff,
                "quotes_collected": len(m.odds_quotes),
            },
            warnings,
            missing,
        )

    def _agent_historical(self, board: AnalysisBlackboard) -> tuple[str, dict[str, Any], list[str], list[str]]:
        m = board.match
        h_gp = m.home_stats.played if m.home_stats else 0
        a_gp = m.away_stats.played if m.away_stats else 0
        h2h_n = len(m.h2h_records)
        missing: list[str] = []
        warnings: list[str] = []
        if h2h_n == 0:
            missing.append("Direct H2H match list not included in feed (neutral H2H weight 1.00 applied).")
        if min(h_gp, a_gp) < 5:
            warnings.append(f"Small seasonal sample (Home GP={h_gp}, Away GP={a_gp}); strong Bayesian shrinkage enforced.")

        summary = (
            f"Evaluated seasonal depth (Home {h_gp} GP, Away {a_gp} GP) and {h2h_n} H2H records "
            "with strict recency decay to prevent historical bias."
        )
        return summary, {"home_played": h_gp, "away_played": a_gp, "h2h_samples": h2h_n}, warnings, missing

    def _agent_team_performance(self, board: AnalysisBlackboard) -> tuple[str, dict[str, Any], list[str], list[str]]:
        m = board.match
        hs = m.home_stats
        as_ = m.away_stats
        missing: list[str] = []
        if not hs or not as_ or (hs.played == 0 and as_.played == 0):
            missing.append("Team seasonal performance table unavailable.")
            board.form_edge_side = "NEUTRAL"
            return "No seasonal team statistics available; relying on league baseline prior.", {}, [], missing

        h_ppg = round(hs.points / max(1, hs.played), 2)
        a_ppg = round(as_.points / max(1, as_.played), 2)
        elo_diff = round(hs.elo_rating - as_.elo_rating, 1)

        if elo_diff >= 45:
            board.form_edge_side = "HOME"
            board.evidence.append(f"{m.home_team} holds +{elo_diff} Elo performance advantage ({h_ppg} vs {a_ppg} PPG).")
        elif elo_diff <= -45:
            board.form_edge_side = "AWAY"
            board.evidence.append(f"{m.away_team} holds {abs(elo_diff)} Elo road superiority ({a_ppg} vs {h_ppg} PPG).")
        else:
            board.form_edge_side = "NEUTRAL"

        if not hs.recent_form or not as_.recent_form:
            missing.append("Last-5 match W/D/L form string partially missing.")

        summary = (
            f"{m.home_team} (Rank {hs.league_position or '-'}, Form '{hs.recent_form or 'N/A'}', {h_ppg} PPG, Elo {hs.elo_rating}) vs "
            f"{m.away_team} (Rank {as_.league_position or '-'}, Form '{as_.recent_form or 'N/A'}', {a_ppg} PPG, Elo {as_.elo_rating})."
        )
        return (
            summary,
            {
                "home_ppg": h_ppg,
                "away_ppg": a_ppg,
                "home_form": hs.recent_form,
                "away_form": as_.recent_form,
                "elo_differential": elo_diff,
            },
            [],
            missing,
        )

    def _agent_player_intel(self, board: AnalysisBlackboard) -> tuple[str, dict[str, Any], list[str], list[str]]:
        m = board.match
        hs = m.home_stats
        as_ = m.away_stats
        h_conf = bool(hs and hs.lineup_confirmed)
        a_conf = bool(as_ and as_.lineup_confirmed)
        h_inj = len(hs.injuries_unavailable) if hs else 0
        a_inj = len(as_.injuries_unavailable) if as_ else 0
        missing: list[str] = []
        warnings: list[str] = []

        if not (h_conf and a_conf):
            missing.append("Official starting XI not yet confirmed (typically released ~60m pre-kickoff).")
        if h_inj > 0 or a_inj > 0:
            warnings.append(f"Documented absences factored into strength priors (Home={h_inj}, Away={a_inj}).")

        summary = (
            f"Lineup confirmed: Home={h_conf}, Away={a_conf}. "
            f"Documented player absences: Home={h_inj}, Away={a_inj}. Unconfirmed lineups never assumed official."
        )
        return (
            summary,
            {"home_lineup_confirmed": h_conf, "away_lineup_confirmed": a_conf, "home_absences": h_inj, "away_absences": a_inj},
            warnings,
            missing,
        )

    def _agent_math(self, board: AnalysisBlackboard) -> tuple[str, dict[str, Any], list[str], list[str]]:
        pred = self.quant_engine.predict_match(board.match)
        board.math_prediction = pred
        board.evidence.append(
            f"Quantitative model estimates xG/Score {pred.expected_home_score} - {pred.expected_away_score} "
            f"(Home {pred.p_home_win*100:.1f}%, Draw {pred.p_draw*100:.1f}%, Away {pred.p_away_win*100:.1f}%)."
        )
        summary = (
            f"Expected score {pred.expected_home_score:.2f} vs {pred.expected_away_score:.2f} "
            f"(Total {pred.expected_total_score:.2f}). Confidence={pred.model_confidence*100:.1f}% "
            f"across {pred.monte_carlo_runs:,} Monte Carlo trials."
        )
        return (
            summary,
            {
                "expected_home": pred.expected_home_score,
                "expected_away": pred.expected_away_score,
                "p_home": pred.p_home_win,
                "p_draw": pred.p_draw,
                "p_away": pred.p_away_win,
                "confidence": pred.model_confidence,
            },
            [],
            [],
        )

    def _agent_match_outcome(self, board: AnalysisBlackboard) -> tuple[str, dict[str, Any], list[str], list[str]]:
        pred = board.math_prediction
        assert pred is not None
        warnings: list[str] = []
        top_side = (
            "HOME"
            if pred.p_home_win >= max(pred.p_draw, pred.p_away_win)
            else ("AWAY" if pred.p_away_win >= pred.p_draw else "DRAW")
        )
        # Cross-check against Team Performance Agent
        if board.form_edge_side in ("HOME", "AWAY") and top_side in ("HOME", "AWAY") and board.form_edge_side != top_side:
            conflict = f"Outcome model leans {top_side}, whereas Elo/PPG differential favors {board.form_edge_side}."
            board.conflicts.append(conflict)
            warnings.append(conflict)

        mc_diff = abs(pred.monte_carlo_home_win - pred.p_home_win) if pred.sport == SportType.FOOTBALL else 0.0
        summary = (
            f"Primary 1X2/Moneyline lean: {top_side} "
            f"(H {pred.p_home_win*100:.1f}% / D {pred.p_draw*100:.1f}% / A {pred.p_away_win*100:.1f}%, "
            f"MC divergence={mc_diff*100:.2f}%)."
        )
        return summary, {"primary_lean": top_side, "mc_divergence": round(mc_diff, 4)}, warnings, []

    def _agent_goals(self, board: AnalysisBlackboard) -> tuple[str, dict[str, Any], list[str], list[str]]:
        pred = board.math_prediction
        assert pred is not None
        if pred.sport != SportType.FOOTBALL:
            return f"Non-football total projection: {pred.expected_total_score} pts/sets.", {}, [], []

        top_score = pred.top_exact_scores[0]["score"] if pred.top_exact_scores else "1-1"
        if pred.p_over_25 >= 0.58:
            board.evidence.append(f"High goal expectation ({pred.expected_total_score:.2f} xG): Over 2.5 at {pred.p_over_25*100:.1f}%.")
        elif pred.p_under_25 >= 0.58:
            board.evidence.append(f"Compact defensive profile ({pred.expected_total_score:.2f} xG): Under 2.5 at {pred.p_under_25*100:.1f}%.")

        summary = (
            f"Over 1.5={pred.p_over_15*100:.1f}%, Over 2.5={pred.p_over_25*100:.1f}%, "
            f"BTTS={pred.p_btts_yes*100:.1f}%, 1st Goal Home={pred.p_first_goal_home*100:.1f}%, "
            f"Most probable exact score={top_score}."
        )
        return (
            summary,
            {
                "p_over_15": pred.p_over_15,
                "p_over_25": pred.p_over_25,
                "p_over_35": pred.p_over_35,
                "p_btts_yes": pred.p_btts_yes,
                "top_exact_score": top_score,
            },
            [],
            [],
        )

    def _agent_odds(self, board: AnalysisBlackboard) -> tuple[str, dict[str, Any], list[str], list[str]]:
        pred = board.math_prediction
        assert pred is not None
        opps = self.quant_engine.evaluate_market_value(
            match=board.match,
            prediction=pred,
            bankroll=board.bankroll_state.current_bankroll,
            kelly_fraction=board.risk_policy.kelly_fraction,
            max_stake_pct=board.risk_policy.max_stake_pct,
            min_ev=board.risk_policy.min_expected_value,
            bookmaker_fallback_url=board.bookmaker_url,
        )
        board.opportunities = opps
        if not opps:
            return "No bookmaker quotes available to compute implied probabilities or overround.", {"markets_priced": 0}, [], []

        margins = [q.bookmaker_margin for q in board.match.odds_quotes if q.bookmaker_margin is not None]
        avg_margin = round((sum(margins) / len(margins)) * 100.0, 2) if margins else 0.0
        movers = [
            f"{q.selection} ({q.movement_pct:+.1f}%)"
            for q in board.match.odds_quotes
            if abs(q.movement_pct) >= 4.0
        ]
        summary = (
            f"Evaluated {len(opps)} market selections. Average bookmaker overround={avg_margin:.2f}%. "
            f"Notable odds movements: {', '.join(movers) if movers else 'Stable lines'}."
        )
        return summary, {"selections_evaluated": len(opps), "avg_overround_pct": avg_margin, "movers": movers}, [], []

    def _agent_value(self, board: AnalysisBlackboard) -> tuple[str, dict[str, Any], list[str], list[str]]:
        pos_opps = [
            o
            for o in board.opportunities
            if o.is_positive_ev and 1.15 <= o.decimal_odds <= board.risk_policy.max_decimal_odds
        ]
        warnings: list[str] = []
        if not pos_opps:
            board.best_opportunity = None
            best_raw = board.opportunities[0] if board.opportunities else None
            best_ev_txt = f" (best EV {best_raw.expected_value*100:+.2f}%)" if best_raw else ""
            return f"Zero selections exceed +{board.risk_policy.min_expected_value*100:.1f}% EV threshold{best_ev_txt}.", {"positive_ev_count": 0}, [], []

        best = pos_opps[0]
        board.best_opportunity = best

        # Check if sharp market steam moved strongly AGAINST our model selection (odds drifted > +10%)
        matching_quote = next(
            (q for q in board.match.odds_quotes if q.market == best.market and q.selection == best.selection),
            None,
        )
        if matching_quote and matching_quote.movement_pct >= 10.0:
            board.steam_against_best_pick = True
            msg = (
                f"Market drift alert: {best.selection} odds drifted +{matching_quote.movement_pct:.1f}% "
                f"from open ({matching_quote.open_decimal_odds} -> {matching_quote.decimal_odds}); verify late team news."
            )
            board.conflicts.append(msg)
            warnings.append(msg)

        board.evidence.append(
            f"Positive EV detected on {best.market}:{best.selection} @ {best.decimal_odds:.2f} "
            f"(Model {best.model_probability*100:.1f}% vs Implied {best.implied_probability*100:.1f}%, EV +{best.expected_value*100:.2f}%)."
        )
        summary = (
            f"Found {len(pos_opps)} +EV selection(s). Top candidate: {best.market} -> {best.selection} "
            f"@ {best.decimal_odds:.2f} ({best.bookmaker}) | EV +{best.expected_value*100:.2f}% | Edge +{best.edge_pct:.2f}%."
        )
        return (
            summary,
            {
                "positive_ev_count": len(pos_opps),
                "top_market": best.market,
                "top_selection": best.selection,
                "top_ev_pct": round(best.expected_value * 100.0, 2),
            },
            warnings,
            [],
        )

    def _agent_risk(self, board: AnalysisBlackboard) -> tuple[str, dict[str, Any], list[str], list[str]]:
        verdict = self.risk_engine.evaluate(
            opportunity=board.best_opportunity,
            state=board.bankroll_state,
            policy=board.risk_policy,
        )
        board.risk_result = verdict
        if board.best_opportunity and verdict.approved:
            board.best_opportunity.recommended_stake_pct = verdict.recommended_stake_pct
            board.best_opportunity.recommended_stake_amount = verdict.recommended_stake_amount
            board.best_opportunity.risk_level = verdict.risk_level

        status_word = "APPROVED" if verdict.approved else "BLOCKED / NO-STAKE"
        summary = (
            f"Risk verdict: {status_word} ({verdict.risk_level.value}). "
            f"Recommended stake: {verdict.recommended_stake_amount:.2f} ({verdict.recommended_stake_pct*100:.2f}%). "
            f"{' '.join(verdict.reasons)}"
        )
        return (
            summary,
            {
                "approved": verdict.approved,
                "risk_level": verdict.risk_level.value,
                "stake_pct": verdict.recommended_stake_pct,
                "stake_amount": verdict.recommended_stake_amount,
            },
            [] if verdict.approved else verdict.reasons,
            [],
        )

    def _synthesize_final_decision(self, board: AnalysisBlackboard) -> MatchDecisionReport:
        t0 = time.perf_counter()
        pred = board.math_prediction
        assert pred is not None
        risk = board.risk_result or RiskAssessmentResult(
            approved=False,
            risk_level=RiskLevel.BLOCKED,
            recommended_stake_pct=0.0,
            recommended_stake_amount=0.0,
            current_bankroll=board.bankroll_state.current_bankroll,
            current_exposure_pct=0.0,
            daily_pnl_pct=0.0,
            consecutive_losses=board.bankroll_state.consecutive_losses,
            reasons=["Risk assessment unavailable."],
        )

        # Penalize consensus confidence if agents flagged conflicts or degraded data quality
        penalty = 0.05 * len(board.conflicts)
        if board.match.provenance.quality_status == DataQualityStatus.DEGRADED:
            penalty += 0.12
        consensus_conf = round(float(max(0.25, min(0.95, pred.model_confidence - penalty))), 4)

        best = board.best_opportunity
        can_recommend = (
            best is not None
            and risk.approved
            and consensus_conf >= board.risk_policy.min_confidence_score
            and board.match.provenance.quality_status != DataQualityStatus.DEGRADED
        )

        if can_recommend and best is not None:
            rec_code = "VALUE_OPPORTUNITY"
            headline = (
                f"VALUE DETECTED: {best.market} ({best.selection}) @ {best.decimal_odds:.2f} "
                f"| EV +{best.expected_value*100:.2f}% | Stake {risk.recommended_stake_amount:,.2f}"
            )
        else:
            rec_code = "NO_BET"
            headline = "NO BET — INSUFFICIENT STATISTICAL EVIDENCE"

        chief_elapsed = round((time.perf_counter() - t0) * 1000.0, 2)
        chief_spec = AGENT_SPECIFICATIONS[0]
        board.reports.insert(
            0,
            AgentExecutionReport(
                agent_id=chief_spec["agent_id"],
                agent_name=chief_spec["agent_name"],
                role=chief_spec["role"],
                status=AgentStatus.COMPLETED,
                summary=(
                    f"Synthesized {len(board.reports)} specialist outputs -> {headline} "
                    f"(Consensus Confidence {consensus_conf*100:.1f}%, Conflicts={len(board.conflicts)})."
                ),
                metrics={
                    "recommendation_code": rec_code,
                    "consensus_confidence": consensus_conf,
                    "conflicts_count": len(board.conflicts),
                },
                warnings=board.conflicts,
                missing_information=board.missing_info,
                execution_ms=chief_elapsed,
            ),
        )

        return MatchDecisionReport(
            match_id=board.match.match_id,
            home_team=board.match.home_team,
            away_team=board.match.away_team,
            competition=board.match.competition,
            kickoff_utc=board.match.kickoff_utc,
            recommendation_code=rec_code,
            headline=headline,
            math_prediction=pred,
            best_opportunity=best if can_recommend else best,
            evaluated_markets=board.opportunities,
            risk_assessment=risk,
            agent_reports=board.reports,
            consensus_confidence=consensus_conf,
            conflicts_identified=board.conflicts,
            missing_information=board.missing_info,
            supporting_evidence=board.evidence,
        )
