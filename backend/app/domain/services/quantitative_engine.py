"""
Quantitative Probability & Odds Pricing Engine.

Implements:
- Empirical Bayes shrinkage of team attack/defense intensities
- Poisson & Dixon-Coles (1997) bivariate low-score adjusted probability matrix
- Elo / Logistic probability calibration
- Reproducible 10,000-trial Gamma-Poisson Monte Carlo simulation
- Power-method (favorite-longshot adjusted) bookmaker margin removal & Expected Value
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Any

import numpy as np
from scipy.stats import norm, poisson

from app.domain.entities.models import (
    DataQualityStatus,
    MatchEntity,
    MatchStatus,
    MathematicalPrediction,
    OddsQuote,
    RiskLevel,
    SportType,
    TeamStatsSnapshot,
    ValueOpportunity,
)


def american_to_decimal(american_odds: str | int | float) -> float | None:
    """Convert American moneyline odds (e.g. '-110', '+260', 'EVEN') to Decimal odds."""
    if american_odds is None:
        return None
    if isinstance(american_odds, str):
        cleaned = american_odds.strip().upper()
        if cleaned in ("EVEN", "EV", "PK"):
            return 2.0
        try:
            val = float(cleaned.replace("+", ""))
        except ValueError:
            return None
    else:
        val = float(american_odds)

    if val == 0:
        return None
    if val > 0:
        return round(1.0 + (val / 100.0), 4)
    return round(1.0 + (100.0 / abs(val)), 4)


def strip_bookmaker_margin_power(decimal_odds_list: list[float]) -> tuple[list[float], float]:
    """
    Remove bookmaker overround using the quantitative Power method:
    Find exponent k > 0 such that sum((1 / O_i)^k) == 1.0.
    Accounts for favorite-longshot bias better than naive proportional scaling.
    Returns (fair_probabilities, overround_margin).
    """
    valid = [o for o in decimal_odds_list if o and o > 1.0]
    if len(valid) < 2:
        probs = [1.0 / o if o and o > 1.0 else 0.0 for o in decimal_odds_list]
        return probs, 0.0

    implied = [1.0 / o for o in valid]
    total_implied = sum(implied)
    margin = total_implied - 1.0

    if abs(margin) < 1e-6:
        return implied, 0.0

    # Bisection for power exponent k in [0.5, 5.0]
    lo, hi = 0.2, 8.0
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        s = sum(p**mid for p in implied)
        if s > 1.0:
            lo = mid
        else:
            hi = mid
    k = 0.5 * (lo + hi)
    fair = [p**k for p in implied]
    norm_factor = sum(fair)
    fair = [p / norm_factor for p in fair]
    return fair, round(margin, 5)


class QuantitativeEngine:
    """Statistically grounded sports prediction and value analysis engine."""

    LEAGUE_AVG_HOME_GOALS = 1.52
    LEAGUE_AVG_AWAY_GOALS = 1.24
    PRIOR_MATCHES_WEIGHT = 6.0
    MAX_GOALS_GRID = 9  # 0..8 goals per team

    def predict_match(
        self,
        match: MatchEntity,
        league_avg_goals_per_team: float = 1.38,
    ) -> MathematicalPrediction:
        if match.sport == SportType.BASKETBALL:
            return self._predict_basketball(match)
        if match.sport == SportType.TENNIS:
            return self._predict_tennis(match)
        return self._predict_football(match, league_avg_goals_per_team)

    def _form_multiplier(self, form_str: str) -> float:
        """Exponentially recency-weighted form multiplier bounded to [0.90, 1.12]."""
        if not form_str:
            return 1.0
        clean = [c for c in form_str.upper() if c in ("W", "D", "L")][-6:]
        if not clean:
            return 1.0
        # Assume rightmost character is most recent
        weights = [0.82 ** (len(clean) - 1 - idx) for idx in range(len(clean))]
        scores = [1.0 if c == "W" else (0.45 if c == "D" else 0.0) for c in clean]
        weighted_avg = sum(w * s for w, s in zip(weights, scores)) / sum(weights)
        # Neutral baseline is ~0.48; map smoothly to [0.91, 1.11]
        delta = (weighted_avg - 0.48) * 0.36
        return float(np.clip(1.0 + delta, 0.90, 1.12))

    def _h2h_multiplier(self, match: MatchEntity) -> tuple[float, float]:
        """Time-decayed subtle H2H modifier (capped strictly to +/- 4% per prompt guidelines)."""
        if not match.h2h_records:
            return 1.0, 1.0
        h_goals = 0.0
        a_goals = 0.0
        w_sum = 0.0
        for idx, rec in enumerate(match.h2h_records[:5]):
            decay = 0.72**idx
            if rec.home_team.lower() == match.home_team.lower():
                h_goals += decay * rec.home_score
                a_goals += decay * rec.away_score
            else:
                h_goals += decay * rec.away_score
                a_goals += decay * rec.home_score
            w_sum += decay

        if w_sum <= 0:
            return 1.0, 1.0
        avg_h = h_goals / w_sum
        avg_a = a_goals / w_sum
        base = 1.38
        mod_h = float(np.clip(1.0 + 0.06 * ((avg_h - base) / base), 0.96, 1.04))
        mod_a = float(np.clip(1.0 + 0.06 * ((avg_a - base) / base), 0.96, 1.04))
        return mod_h, mod_a

    def _estimate_team_strengths(
        self,
        stats: TeamStatsSnapshot | None,
        league_avg: float,
    ) -> tuple[float, float, float]:
        """
        Empirical Bayes shrinkage of attack & defense strengths toward 1.0.
        Returns (attack_strength, defense_weakness, shrinkage_confidence).
        """
        if stats is None or stats.played <= 0:
            return 1.0, 1.0, 0.25

        k = self.PRIOR_MATCHES_WEIGHT
        n = float(stats.played)
        shrinkage_weight = n / (n + k)

        att = (stats.goals_for + k * league_avg) / ((n + k) * league_avg)
        dfn = (stats.goals_against + k * league_avg) / ((n + k) * league_avg)

        # Injury penalty if key unavailable players are documented
        if stats.injuries_unavailable:
            injury_count = min(len(stats.injuries_unavailable), 4)
            att *= 1.0 - (0.018 * injury_count)
            dfn *= 1.0 + (0.015 * injury_count)

        return (
            float(np.clip(att, 0.45, 2.35)),
            float(np.clip(dfn, 0.45, 2.35)),
            float(shrinkage_weight),
        )

    @staticmethod
    def _dixon_coles_tau(x: int, y: int, lam: float, mu: float, rho: float) -> float:
        """Dixon & Coles (1997) low-scoring match correlation factor."""
        if x == 0 and y == 0:
            return max(0.01, 1.0 - lam * mu * rho)
        if x == 0 and y == 1:
            return max(0.01, 1.0 + lam * rho)
        if x == 1 and y == 0:
            return max(0.01, 1.0 + mu * rho)
        if x == 1 and y == 1:
            return max(0.01, 1.0 - rho)
        return 1.0

    def _predict_football(
        self,
        match: MatchEntity,
        league_avg: float,
    ) -> MathematicalPrediction:
        has_independent_stats = bool(
            match.home_stats
            and match.away_stats
            and match.home_stats.played >= 3
            and match.away_stats.played >= 3
        )

        home_att, home_def, w_home = self._estimate_team_strengths(match.home_stats, league_avg)
        away_att, away_def, w_away = self._estimate_team_strengths(match.away_stats, league_avg)

        form_h = self._form_multiplier(match.home_stats.recent_form if match.home_stats else "")
        form_a = self._form_multiplier(match.away_stats.recent_form if match.away_stats else "")
        h2h_h, h2h_a = self._h2h_multiplier(match)

        base_h = self.LEAGUE_AVG_HOME_GOALS * (league_avg / 1.38)
        base_a = self.LEAGUE_AVG_AWAY_GOALS * (league_avg / 1.38)

        lam = float(np.clip(base_h * home_att * away_def * form_h * h2h_h, 0.25, 4.20))
        mu = float(np.clip(base_a * away_att * home_def * form_a * h2h_a, 0.20, 3.80))

        # If independent seasonal table stats are unavailable, calibrate baseline intensity
        # from Power-method de-vigged market prior so we never fabricate phantom edges on unknown teams
        if not has_independent_stats and match.status != MatchStatus.LIVE:
            oh = next((q.decimal_odds for q in match.odds_quotes if q.market == "1X2" and q.selection == "HOME"), None)
            od = next((q.decimal_odds for q in match.odds_quotes if q.market == "1X2" and q.selection == "DRAW"), None)
            oa = next((q.decimal_odds for q in match.odds_quotes if q.market == "1X2" and q.selection == "AWAY"), None)
            if oh and od and oa:
                fair_1x2, _ = strip_bookmaker_margin_power([oh, od, oa])
                fh, fd, fa = fair_1x2[0], fair_1x2[1], fair_1x2[2]
                tot_g = float(np.clip(2.90 - (fd - 0.25) * 3.0, 2.05, 3.45))
                share_h = float(np.clip(fh / max(0.05, fh + fa), 0.20, 0.80))
                lam = round(tot_g * share_h, 3)
                mu = round(tot_g * (1.0 - share_h), 3)

        # Live In-Play Score-Conditioned Remaining-Time Adjustment
        is_live_scored = (
            match.status == MatchStatus.LIVE
            and match.home_score is not None
            and match.away_score is not None
        )
        cur_h = int(match.home_score or 0) if is_live_scored else 0
        cur_a = int(match.away_score or 0) if is_live_scored else 0
        rem_fraction = 1.0
        if is_live_scored:
            min_match = re.search(r"(\d+)", match.status_detail or "")
            minute = int(min_match.group(1)) if min_match else (45 if "half" in (match.status_detail or "").lower() else 50)
            rem_fraction = float(np.clip((93.0 - min(minute, 92)) / 90.0, 0.04, 1.0))

        eff_lam = max(0.04, lam * rem_fraction)
        eff_mu = max(0.04, mu * rem_fraction)

        # Valid Dixon-Coles rho parameter
        rho = -0.065 if not is_live_scored else 0.0
        min_rho = -min(1.0 / max(eff_lam, 0.5), 1.0 / max(eff_mu, 0.5)) * 0.75
        rho = max(rho, min_rho)

        goals = np.arange(self.MAX_GOALS_GRID)
        pmf_h = poisson.pmf(goals, eff_lam)
        pmf_a = poisson.pmf(goals, eff_mu)
        rem_matrix = np.outer(pmf_h, pmf_a)

        if rho != 0.0:
            for x in (0, 1):
                for y in (0, 1):
                    rem_matrix[x, y] *= self._dixon_coles_tau(x, y, eff_lam, eff_mu, rho)
        rem_matrix /= rem_matrix.sum()

        # Shift remaining goals matrix by current live score (cur_h, cur_a)
        max_final = self.MAX_GOALS_GRID + max(cur_h, cur_a)
        matrix = np.zeros((max_final, max_final), dtype=float)
        for x in range(self.MAX_GOALS_GRID):
            for y in range(self.MAX_GOALS_GRID):
                matrix[cur_h + x, cur_a + y] += rem_matrix[x, y]

        p_home_dc = float(np.tril(matrix, -1).sum())
        p_draw_dc = float(np.trace(matrix))
        p_away_dc = float(np.triu(matrix, 1).sum())

        if is_live_scored or not has_independent_stats:
            p_home, p_draw, p_away = p_home_dc, p_draw_dc, p_away_dc
        else:
            # Logistic Elo / Points-per-game calibration blend (12%) to regularize tails
            elo_h = match.home_stats.elo_rating if match.home_stats else 1500.0
            elo_a = match.away_stats.elo_rating if match.away_stats else 1500.0
            elo_diff = (elo_h + 55.0) - elo_a
            p_home_elo = 1.0 / (1.0 + 10.0 ** (-elo_diff / 400.0))
            non_draw = max(1e-6, 1.0 - p_draw_dc)
            p_home = 0.88 * p_home_dc + 0.12 * (non_draw * p_home_elo)
            p_away = 0.88 * p_away_dc + 0.12 * (non_draw * (1.0 - p_home_elo))
            p_draw = p_draw_dc
            norm_1x2 = p_home + p_draw + p_away
            p_home, p_draw, p_away = p_home / norm_1x2, p_draw / norm_1x2, p_away / norm_1x2

        # Goal line probabilities directly from calibrated matrix
        f_goals = np.arange(max_final)
        idx_sum = f_goals[:, None] + f_goals[None, :]
        p_over_05 = float(matrix[idx_sum > 0].sum())
        p_over_15 = float(matrix[idx_sum > 1].sum())
        p_over_25 = float(matrix[idx_sum > 2].sum())
        p_over_35 = float(matrix[idx_sum > 3].sum())
        p_under_25 = 1.0 - p_over_25
        p_under_35 = 1.0 - p_over_35

        # Both Teams to Score
        p_btts_yes = float(matrix[1:, 1:].sum())
        p_btts_no = 1.0 - p_btts_yes

        # First Team to Score
        p_no_goal = float(matrix[0, 0])
        total_rate = eff_lam + eff_mu
        p_first_home = 1.0 if (cur_h > 0 and cur_a == 0) else ((1.0 - p_no_goal) * (eff_lam / total_rate))
        p_first_away = 1.0 if (cur_a > 0 and cur_h == 0) else ((1.0 - p_no_goal) * (eff_mu / total_rate))

        # Half-time / Second-half goal split
        p_fh_over_05 = 1.0 if (cur_h + cur_a > 0) else (1.0 - math.exp(-0.44 * total_rate))
        p_sh_over_05 = 1.0 - math.exp(-0.56 * total_rate)

        # Reproducible 10,000-trial Gamma-Poisson Monte Carlo simulation
        seed_bytes = hashlib.sha256(f"{match.match_id}:{eff_lam:.4f}:{eff_mu:.4f}:{cur_h}:{cur_a}".encode()).digest()
        seed_int = int.from_bytes(seed_bytes[:4], "little")
        rng = np.random.default_rng(seed_int)
        tempo = rng.gamma(shape=25.0, scale=1.0 / 25.0, size=10000)
        sim_h = cur_h + rng.poisson(eff_lam * tempo)
        sim_a = cur_a + rng.poisson(eff_mu * tempo)
        mc_home_win = float(np.mean(sim_h > sim_a))
        mc_over_25 = float(np.mean((sim_h + sim_a) > 2))

        # Exact score distribution (0..5 x 0..5)
        exact_scores: dict[str, float] = {}
        flat_scores: list[dict[str, Any]] = []
        grid_bound = min(6, max_final)
        for i in range(grid_bound):
            for j in range(grid_bound):
                prob = round(float(matrix[i, j]), 4)
                key = f"{i}-{j}"
                exact_scores[key] = prob
                flat_scores.append({"score": key, "probability": prob})
        flat_scores.sort(key=lambda item: item["probability"], reverse=True)

        # Confidence strictly reflects whether independent verified team table stats exist
        sample_conf = 0.5 * (w_home + w_away)
        if not has_independent_stats:
            confidence = 0.46  # Honest below-threshold confidence when independent team stats missing
        else:
            quality_bonus = (
                0.15
                if match.provenance.quality_status == DataQualityStatus.VERIFIED
                else (0.06 if match.provenance.quality_status == DataQualityStatus.PARTIAL else -0.10)
            )
            mc_agreement = 1.0 - min(0.25, abs(mc_home_win - p_home))
            confidence = float(np.clip(0.48 + 0.34 * sample_conf + quality_bonus * mc_agreement, 0.30, 0.92))

        exp_h_final = round(cur_h + eff_lam, 3) if is_live_scored else round(lam, 3)
        exp_a_final = round(cur_a + eff_mu, 3) if is_live_scored else round(mu, 3)

        return MathematicalPrediction(
            match_id=match.match_id,
            sport=match.sport,
            expected_home_score=exp_h_final,
            expected_away_score=exp_a_final,
            expected_total_score=round(exp_h_final + exp_a_final, 3),
            p_home_win=round(p_home, 4),
            p_draw=round(p_draw, 4),
            p_away_win=round(p_away, 4),
            p_over_05=round(p_over_05, 4),
            p_over_15=round(p_over_15, 4),
            p_over_25=round(p_over_25, 4),
            p_over_35=round(p_over_35, 4),
            p_under_25=round(p_under_25, 4),
            p_under_35=round(p_under_35, 4),
            p_btts_yes=round(p_btts_yes, 4),
            p_btts_no=round(p_btts_no, 4),
            p_first_goal_home=round(p_first_home, 4),
            p_first_goal_away=round(p_first_away, 4),
            p_no_goal=round(p_no_goal, 4),
            p_first_half_over_05=round(p_fh_over_05, 4),
            p_second_half_over_05=round(p_sh_over_05, 4),
            exact_score_matrix=exact_scores,
            top_exact_scores=flat_scores[:6],
            dixon_coles_rho=round(rho, 4),
            bayesian_shrinkage_weight=round(sample_conf, 3),
            monte_carlo_runs=10000,
            monte_carlo_home_win=round(mc_home_win, 4),
            monte_carlo_over_25=round(mc_over_25, 4),
            model_confidence=round(confidence, 4),
            methodology=[
                "Empirical Bayes Attack/Defense Shrinkage (prior k=6.0 matches)",
                f"Dixon-Coles (1997) Bivariate Goal Matrix (rho={rho:.3f})",
                "Logistic Elo Rating Tail Calibration (88% Goal Matrix / 12% Elo)",
                "10,000-Trial Gamma-Poisson Overdispersed Monte Carlo Cross-Check",
            ],
        )

    def _predict_basketball(self, match: MatchEntity) -> MathematicalPrediction:
        """Gaussian Margin & Elo model for Basketball."""
        h_stats = match.home_stats
        a_stats = match.away_stats
        base_pts = 112.5
        h_off = (h_stats.goals_for / h_stats.played) if (h_stats and h_stats.played > 0 and h_stats.goals_for > 50) else base_pts + 1.8
        a_off = (a_stats.goals_for / a_stats.played) if (a_stats and a_stats.played > 0 and a_stats.goals_for > 50) else base_pts - 1.2

        elo_h = h_stats.elo_rating if h_stats else 1500.0
        elo_a = a_stats.elo_rating if a_stats else 1500.0
        spread_mean = 3.2 + (elo_h - elo_a) / 28.0 + 0.35 * (h_off - a_off)
        spread_sd = 12.0

        p_home = float(1.0 - norm.cdf(0.0, loc=spread_mean, scale=spread_sd))
        p_away = 1.0 - p_home
        exp_h = round(base_pts + 0.5 * spread_mean, 1)
        exp_a = round(base_pts - 0.5 * spread_mean, 1)

        return MathematicalPrediction(
            match_id=match.match_id,
            sport=SportType.BASKETBALL,
            expected_home_score=exp_h,
            expected_away_score=exp_a,
            expected_total_score=round(exp_h + exp_a, 1),
            p_home_win=round(p_home, 4),
            p_draw=0.0,
            p_away_win=round(p_away, 4),
            model_confidence=0.62 if (h_stats and h_stats.played >= 5) else 0.48,
            methodology=["Gaussian Point-Spread Margin Model (sigma=12.0 pts)", "Elo Win-Rate Calibration"],
        )

    def _predict_tennis(self, match: MatchEntity) -> MathematicalPrediction:
        """Logistic Elo Player Model for Tennis."""
        elo_h = match.home_stats.elo_rating if match.home_stats else 1500.0
        elo_a = match.away_stats.elo_rating if match.away_stats else 1500.0
        p_home = 1.0 / (1.0 + 10.0 ** (-(elo_h - elo_a) / 400.0))
        p_away = 1.0 - p_home
        return MathematicalPrediction(
            match_id=match.match_id,
            sport=SportType.TENNIS,
            expected_home_score=round(2.0 * p_home, 2),
            expected_away_score=round(2.0 * p_away, 2),
            expected_total_score=2.35,
            p_home_win=round(p_home, 4),
            p_draw=0.0,
            p_away_win=round(p_away, 4),
            model_confidence=0.55,
            methodology=["Player Elo Logistic Win-Probability Model"],
        )

    def evaluate_market_value(
        self,
        match: MatchEntity,
        prediction: MathematicalPrediction,
        bankroll: float,
        kelly_fraction: float = 0.25,
        max_stake_pct: float = 0.03,
        min_ev: float = 0.03,
        bookmaker_fallback_url: str = "",
    ) -> list[ValueOpportunity]:
        """
        Compare all available bookmaker odds against model probabilities,
        strip bookmaker margin per market, and calculate Expected Value & Fractional Kelly.
        """
        if not match.odds_quotes:
            return []

        prob_lookup: dict[tuple[str, str], float] = {
            ("1X2", "HOME"): prediction.p_home_win,
            ("1X2", "DRAW"): prediction.p_draw,
            ("1X2", "AWAY"): prediction.p_away_win,
            ("MONEYLINE", "HOME"): prediction.p_home_win,
            ("MONEYLINE", "AWAY"): prediction.p_away_win,
            ("OVER_UNDER_2.5", "OVER_2.5"): prediction.p_over_25,
            ("OVER_UNDER_2.5", "UNDER_2.5"): prediction.p_under_25,
            ("OVER_UNDER_1.5", "OVER_1.5"): prediction.p_over_15,
            ("OVER_UNDER_1.5", "UNDER_1.5"): 1.0 - prediction.p_over_15,
            ("OVER_UNDER_3.5", "OVER_3.5"): prediction.p_over_35,
            ("OVER_UNDER_3.5", "UNDER_3.5"): prediction.p_under_35,
            ("BTTS", "BTTS_YES"): prediction.p_btts_yes,
            ("BTTS", "BTTS_NO"): prediction.p_btts_no,
        }

        # Group quotes by (bookmaker, market) to strip overround accurately
        grouped: dict[tuple[str, str], list[OddsQuote]] = {}
        for q in match.odds_quotes:
            if q.decimal_odds and q.decimal_odds > 1.01:
                grouped.setdefault((q.bookmaker, q.market), []).append(q)

        opportunities: list[ValueOpportunity] = []
        for (_, market), quotes in grouped.items():
            fair_probs, margin = strip_bookmaker_margin_power([q.decimal_odds for q in quotes])
            for idx, q in enumerate(quotes):
                q.implied_probability = round(1.0 / q.decimal_odds, 4)
                q.fair_probability = round(fair_probs[idx], 4) if len(quotes) >= 2 else None
                q.bookmaker_margin = margin if len(quotes) >= 2 else None
                if q.open_decimal_odds and q.open_decimal_odds > 1.0:
                    q.movement_pct = round(
                        ((q.decimal_odds - q.open_decimal_odds) / q.open_decimal_odds) * 100.0, 2
                    )

                model_prob = prob_lookup.get((market, q.selection))
                if model_prob is None or model_prob <= 0.01:
                    continue

                ev = (model_prob * q.decimal_odds) - 1.0
                edge = model_prob - q.implied_probability
                b = q.decimal_odds - 1.0
                kelly_full = max(0.0, (model_prob * b - (1.0 - model_prob)) / b) if b > 0 else 0.0
                rec_pct = min(max_stake_pct, kelly_full * kelly_fraction) if ev >= min_ev else 0.0
                rec_amt = round(bankroll * rec_pct, 2)

                if ev >= 0.08 and prediction.model_confidence >= 0.68:
                    risk_lvl = RiskLevel.LOW if q.decimal_odds <= 2.6 else RiskLevel.MODERATE
                elif ev >= min_ev and prediction.model_confidence >= 0.56:
                    risk_lvl = RiskLevel.MODERATE if q.decimal_odds <= 3.4 else RiskLevel.HIGH
                else:
                    risk_lvl = RiskLevel.HIGH

                opportunities.append(
                    ValueOpportunity(
                        match_id=match.match_id,
                        market=market,
                        selection=q.selection,
                        bookmaker=q.bookmaker,
                        decimal_odds=round(q.decimal_odds, 3),
                        open_decimal_odds=q.open_decimal_odds,
                        implied_probability=q.implied_probability,
                        fair_market_probability=q.fair_probability,
                        model_probability=round(model_prob, 4),
                        expected_value=round(ev, 4),
                        edge_pct=round(edge * 100.0, 2),
                        confidence_score=prediction.model_confidence,
                        kelly_full_fraction=round(kelly_full, 4),
                        recommended_stake_pct=round(rec_pct, 4),
                        recommended_stake_amount=rec_amt,
                        risk_level=risk_lvl,
                        is_positive_ev=bool(ev >= min_ev),
                        bookmaker_url=q.bookmaker_url or bookmaker_fallback_url,
                        notes=(
                            f"Margin={margin*100:.2f}%"
                            if q.bookmaker_margin is not None
                            else "Single-side quote"
                        ),
                    )
                )

        opportunities.sort(key=lambda item: item.expected_value, reverse=True)
        return opportunities
