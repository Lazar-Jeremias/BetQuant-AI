"""
Chronological Historical Simulation & Walk-Forward Backtesting Engine.

Strictly prevents data leakage:
- Matches are sorted chronologically by kickoff timestamp.
- At match t, team ratings, goals scored, and goals conceded are accumulated
  ONLY from finished matches strictly prior to t (< kickoff_t).
- Evaluates Brier Score, Log Loss, Calibration Curves, Accuracy, Max Drawdown,
  and compares staking strategies (Flat 1%, Quarter-Kelly, Half-Kelly).
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any

import numpy as np

from app.domain.entities.models import (
    DataProvenance,
    DataQualityStatus,
    MatchEntity,
    MatchStatus,
    SportType,
    TeamStatsSnapshot,
    utc_now,
)
from app.domain.services.quantitative_engine import (
    QuantitativeEngine,
    strip_bookmaker_margin_power,
)


@dataclass
class HistoricalMatchSample:
    match_id: str
    kickoff_utc: str
    competition: str
    home_team: str
    away_team: str
    home_goals: int
    away_goals: int
    odds_home: float | None = None
    odds_draw: float | None = None
    odds_away: float | None = None


class ChronologicalBacktester:
    """Walk-forward quantitative model backtester with zero look-ahead leakage."""

    def __init__(self, engine: QuantitativeEngine | None = None) -> None:
        self.engine = engine or QuantitativeEngine()

    def run_backtest(
        self,
        matches: list[HistoricalMatchSample],
        initial_bankroll: float = 50000.0,
        min_ev: float = 0.03,
        warmup_matches: int = 10,
    ) -> dict[str, Any]:
        ordered = sorted(matches, key=lambda m: m.kickoff_utc)
        if len(ordered) <= warmup_matches:
            warmup_matches = max(2, len(ordered) // 3)

        # Rolling historical state updated ONLY after evaluating each match
        team_history: dict[str, dict[str, Any]] = {}

        brier_scores: list[float] = []
        log_losses: list[float] = []
        correct_top_pick = 0
        evaluated_count = 0
        calibration_bins: dict[int, list[tuple[float, int]]] = {i: [] for i in range(10)}

        strategies = {
            "flat_1pct": {"bankroll": initial_bankroll, "peak": initial_bankroll, "max_dd": 0.0, "bets": 0, "wins": 0, "staked": 0.0},
            "quarter_kelly": {"bankroll": initial_bankroll, "peak": initial_bankroll, "max_dd": 0.0, "bets": 0, "wins": 0, "staked": 0.0},
            "half_kelly": {"bankroll": initial_bankroll, "peak": initial_bankroll, "max_dd": 0.0, "bets": 0, "wins": 0, "staked": 0.0},
        }
        equity_curve: list[dict[str, Any]] = []
        clv_edges: list[float] = []

        for idx, sample in enumerate(ordered):
            h_rec = team_history.get(
                sample.home_team,
                {"played": 0, "gf": 0, "ga": 0, "elo": 1500.0, "form": ""},
            )
            a_rec = team_history.get(
                sample.away_team,
                {"played": 0, "gf": 0, "ga": 0, "elo": 1500.0, "form": ""},
            )

            if idx >= warmup_matches:
                now = utc_now()
                entity = MatchEntity(
                    match_id=sample.match_id,
                    external_id=sample.match_id,
                    sport=SportType.FOOTBALL,
                    competition=sample.competition,
                    competition_code="HIST",
                    country="International",
                    home_team=sample.home_team,
                    away_team=sample.away_team,
                    kickoff_utc=now,
                    status=MatchStatus.FINISHED,
                    provenance=DataProvenance(
                        source="ChronologicalBacktest",
                        collected_at=now,
                        match_identifier=sample.match_id,
                        quality_status=DataQualityStatus.VERIFIED,
                        last_updated=now,
                    ),
                    home_stats=TeamStatsSnapshot(
                        team_id=sample.home_team,
                        team_name=sample.home_team,
                        played=h_rec["played"],
                        goals_for=h_rec["gf"],
                        goals_against=h_rec["ga"],
                        elo_rating=h_rec["elo"],
                        recent_form=h_rec["form"][-5:],
                    ),
                    away_stats=TeamStatsSnapshot(
                        team_id=sample.away_team,
                        team_name=sample.away_team,
                        played=a_rec["played"],
                        goals_for=a_rec["gf"],
                        goals_against=a_rec["ga"],
                        elo_rating=a_rec["elo"],
                        recent_form=a_rec["form"][-5:],
                    ),
                )

                pred = self.engine.predict_match(entity)
                probs = [pred.p_home_win, pred.p_draw, pred.p_away_win]

                actual_idx = (
                    0 if sample.home_goals > sample.away_goals
                    else (1 if sample.home_goals == sample.away_goals else 2)
                )
                outcomes = [1 if i == actual_idx else 0 for i in range(3)]

                # Multi-class Brier score & Log Loss
                brier = sum((p - y) ** 2 for p, y in zip(probs, outcomes)) / 3.0
                eps_p = min(max(probs[actual_idx], 1e-6), 1.0 - 1e-6)
                ll = -math.log(eps_p)
                brier_scores.append(brier)
                log_losses.append(ll)
                if int(np.argmax(probs)) == actual_idx:
                    correct_top_pick += 1
                evaluated_count += 1

                for p_val, y_val in zip(probs, outcomes):
                    bucket = min(9, int(p_val * 10))
                    calibration_bins[bucket].append((p_val, y_val))

                # Simulate value strategies ONLY when real historical bookmaker odds exist
                odds_triplet = [sample.odds_home, sample.odds_draw, sample.odds_away]
                if all(o is not None and o > 1.02 for o in odds_triplet):
                    clean_odds = [float(o) for o in odds_triplet]  # type: ignore[arg-type]
                    fair_probs, _ = strip_bookmaker_margin_power(clean_odds)
                    evs = [(probs[i] * clean_odds[i]) - 1.0 for i in range(3)]
                    best_i = int(np.argmax(evs))
                    if evs[best_i] >= min_ev:
                        o_sel = clean_odds[best_i]
                        p_sel = probs[best_i]
                        won = best_i == actual_idx
                        clv_edges.append(p_sel - fair_probs[best_i])
                        b_net = o_sel - 1.0
                        kelly = max(0.0, (p_sel * b_net - (1.0 - p_sel)) / b_net)

                        for s_name, frac in (
                            ("flat_1pct", None),
                            ("quarter_kelly", 0.25),
                            ("half_kelly", 0.50),
                        ):
                            st = strategies[s_name]
                            bk = st["bankroll"]
                            if bk <= 0:
                                continue
                            pct = 0.01 if frac is None else min(0.04, kelly * frac)
                            stake = bk * pct
                            if stake <= 0:
                                continue
                            st["bets"] += 1
                            st["staked"] += stake
                            if won:
                                st["wins"] += 1
                                st["bankroll"] += stake * b_net
                            else:
                                st["bankroll"] -= stake
                            st["peak"] = max(st["peak"], st["bankroll"])
                            dd = (st["peak"] - st["bankroll"]) / st["peak"] if st["peak"] > 0 else 0.0
                            st["max_dd"] = max(st["max_dd"], dd)

                equity_curve.append(
                    {
                        "step": evaluated_count,
                        "date": sample.kickoff_utc[:10],
                        "match": f"{sample.home_team} vs {sample.away_team}",
                        "flat_1pct": round(strategies["flat_1pct"]["bankroll"], 2),
                        "quarter_kelly": round(strategies["quarter_kelly"]["bankroll"], 2),
                        "half_kelly": round(strategies["half_kelly"]["bankroll"], 2),
                    }
                )

            # Update rolling team statistics AFTER match evaluation (strictly zero leakage)
            self._update_team_state(team_history, sample)

        calibration_report = []
        for b_idx, pairs in calibration_bins.items():
            if pairs:
                avg_pred = sum(p for p, _ in pairs) / len(pairs)
                emp_rate = sum(y for _, y in pairs) / len(pairs)
                calibration_report.append(
                    {
                        "bucket": f"{b_idx*10}-{(b_idx+1)*10}%",
                        "samples": len(pairs),
                        "predicted_prob": round(avg_pred, 4),
                        "observed_frequency": round(emp_rate, 4),
                    }
                )

        strategy_summaries = {}
        for name, st in strategies.items():
            net_profit = st["bankroll"] - initial_bankroll
            roi = (net_profit / st["staked"] * 100.0) if st["staked"] > 0 else 0.0
            strategy_summaries[name] = {
                "initial_bankroll": initial_bankroll,
                "final_bankroll": round(st["bankroll"], 2),
                "hypothetical_net_pnl": round(net_profit, 2),
                "roi_pct": round(roi, 2),
                "max_drawdown_pct": round(st["max_dd"] * 100.0, 2),
                "total_bets": st["bets"],
                "win_rate_pct": round((st["wins"] / st["bets"] * 100.0), 2) if st["bets"] > 0 else 0.0,
            }

        return {
            "disclaimer": "HYPOTHETICAL BACKTEST RESULTS ON HISTORICAL DATA — NOT ACTUAL PROFITS OR FUTURE GUARANTEES.",
            "total_matches_loaded": len(ordered),
            "warmup_training_matches": warmup_matches,
            "out_of_sample_evaluated": evaluated_count,
            "accuracy_top_outcome_pct": round((correct_top_pick / evaluated_count * 100.0), 2) if evaluated_count else 0.0,
            "brier_score": round(float(np.mean(brier_scores)), 4) if brier_scores else None,
            "log_loss": round(float(np.mean(log_losses)), 4) if log_losses else None,
            "avg_model_edge_vs_fair_pct": round(float(np.mean(clv_edges) * 100.0), 2) if clv_edges else 0.0,
            "calibration": calibration_report,
            "strategies": strategy_summaries,
            "equity_curve": equity_curve[-80:],
        }

    @staticmethod
    def _update_team_state(
        history: dict[str, dict[str, Any]],
        sample: HistoricalMatchSample,
    ) -> None:
        h = history.setdefault(
            sample.home_team, {"played": 0, "gf": 0, "ga": 0, "elo": 1500.0, "form": ""}
        )
        a = history.setdefault(
            sample.away_team, {"played": 0, "gf": 0, "ga": 0, "elo": 1500.0, "form": ""}
        )

        h["played"] += 1
        h["gf"] += sample.home_goals
        h["ga"] += sample.away_goals

        a["played"] += 1
        a["gf"] += sample.away_goals
        a["ga"] += sample.home_goals

        if sample.home_goals > sample.away_goals:
            s_h, s_a = 1.0, 0.0
            h["form"] = (h["form"] + "W")[-10:]
            a["form"] = (a["form"] + "L")[-10:]
        elif sample.home_goals == sample.away_goals:
            s_h, s_a = 0.5, 0.5
            h["form"] = (h["form"] + "D")[-10:]
            a["form"] = (a["form"] + "D")[-10:]
        else:
            s_h, s_a = 0.0, 1.0
            h["form"] = (h["form"] + "L")[-10:]
            a["form"] = (a["form"] + "W")[-10:]

        exp_h = 1.0 / (1.0 + 10.0 ** (-((h["elo"] + 50.0) - a["elo"]) / 400.0))
        k_factor = 22.0
        h["elo"] += k_factor * (s_h - exp_h)
        a["elo"] += k_factor * (s_a - (1.0 - exp_h))
