"""
Conservative Risk Management & Bankroll Protection Engine.

Enforces:
- Fractional Kelly Criterion stake sizing (never progressive/Martingale after losses)
- Single-bet maximum exposure cap
- Daily & weekly maximum exposure / stop-loss circuit breakers
- Consecutive loss circuit breaker
- Minimum Expected Value & Confidence thresholds
"""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.entities.models import (
    RiskAssessmentResult,
    RiskLevel,
    ValueOpportunity,
)


@dataclass
class BankrollState:
    current_bankroll: float
    initial_bankroll: float
    active_exposure_amount: float = 0.0
    daily_realized_pnl: float = 0.0
    weekly_realized_pnl: float = 0.0
    consecutive_losses: int = 0
    kill_switch_active: bool = False


@dataclass
class RiskPolicyConfig:
    kelly_fraction: float = 0.25
    max_stake_pct: float = 0.03
    max_daily_exposure_pct: float = 0.12
    daily_stop_loss_pct: float = 0.08
    weekly_stop_loss_pct: float = 0.15
    max_consecutive_losses: int = 5
    min_expected_value: float = 0.03
    min_confidence_score: float = 0.58
    max_decimal_odds: float = 6.50


class ConservativeRiskEngine:
    """Evaluates opportunities against strict institutional bankroll constraints."""

    def evaluate(
        self,
        opportunity: ValueOpportunity | None,
        state: BankrollState,
        policy: RiskPolicyConfig,
    ) -> RiskAssessmentResult:
        bankroll = max(0.0, state.current_bankroll)
        exposure_pct = (state.active_exposure_amount / bankroll) if bankroll > 0 else 1.0
        daily_pnl_pct = (state.daily_realized_pnl / max(1.0, state.initial_bankroll))
        weekly_pnl_pct = (state.weekly_realized_pnl / max(1.0, state.initial_bankroll))

        reasons: list[str] = []

        if state.kill_switch_active:
            return RiskAssessmentResult(
                approved=False,
                risk_level=RiskLevel.BLOCKED,
                recommended_stake_pct=0.0,
                recommended_stake_amount=0.0,
                current_bankroll=bankroll,
                current_exposure_pct=round(exposure_pct, 4),
                daily_pnl_pct=round(daily_pnl_pct, 4),
                consecutive_losses=state.consecutive_losses,
                reasons=["Admin Emergency Kill-Switch is active."],
            )

        if bankroll <= 0:
            return RiskAssessmentResult(
                approved=False,
                risk_level=RiskLevel.BLOCKED,
                recommended_stake_pct=0.0,
                recommended_stake_amount=0.0,
                current_bankroll=0.0,
                current_exposure_pct=1.0,
                daily_pnl_pct=round(daily_pnl_pct, 4),
                consecutive_losses=state.consecutive_losses,
                reasons=["Available bankroll is zero."],
            )

        if opportunity is None:
            return RiskAssessmentResult(
                approved=False,
                risk_level=RiskLevel.LOW,
                recommended_stake_pct=0.0,
                recommended_stake_amount=0.0,
                current_bankroll=bankroll,
                current_exposure_pct=round(exposure_pct, 4),
                daily_pnl_pct=round(daily_pnl_pct, 4),
                consecutive_losses=state.consecutive_losses,
                reasons=["No market quotes or positive value candidate available."],
            )

        # Circuit breakers
        if daily_pnl_pct <= -abs(policy.daily_stop_loss_pct):
            reasons.append(
                f"Daily stop-loss circuit breaker triggered ({daily_pnl_pct*100:.2f}% <= -{policy.daily_stop_loss_pct*100:.1f}%)."
            )
        if weekly_pnl_pct <= -abs(policy.weekly_stop_loss_pct):
            reasons.append(
                f"Weekly stop-loss circuit breaker triggered ({weekly_pnl_pct*100:.2f}% <= -{policy.weekly_stop_loss_pct*100:.1f}%)."
            )
        if state.consecutive_losses >= policy.max_consecutive_losses:
            reasons.append(
                f"Consecutive-loss limit reached ({state.consecutive_losses} >= {policy.max_consecutive_losses}). Human review required."
            )
        if exposure_pct >= policy.max_daily_exposure_pct:
            reasons.append(
                f"Active portfolio exposure ({exposure_pct*100:.2f}%) reached limit ({policy.max_daily_exposure_pct*100:.1f}%)."
            )

        # Statistical threshold checks
        if opportunity.expected_value < policy.min_expected_value:
            reasons.append(
                f"Expected Value ({opportunity.expected_value*100:.2f}%) below minimum threshold ({policy.min_expected_value*100:.1f}%)."
            )
        if opportunity.confidence_score < policy.min_confidence_score:
            reasons.append(
                f"Model confidence ({opportunity.confidence_score*100:.1f}%) below minimum threshold ({policy.min_confidence_score*100:.1f}%)."
            )
        if opportunity.decimal_odds > policy.max_decimal_odds:
            reasons.append(
                f"High-variance longshot odds ({opportunity.decimal_odds:.2f}) exceed conservative cap ({policy.max_decimal_odds:.2f})."
            )

        if reasons:
            return RiskAssessmentResult(
                approved=False,
                risk_level=RiskLevel.BLOCKED,
                recommended_stake_pct=0.0,
                recommended_stake_amount=0.0,
                current_bankroll=bankroll,
                current_exposure_pct=round(exposure_pct, 4),
                daily_pnl_pct=round(daily_pnl_pct, 4),
                consecutive_losses=state.consecutive_losses,
                reasons=reasons,
            )

        # Fractional Kelly sizing — explicitly reduced (never increased!) during drawdowns
        b = opportunity.decimal_odds - 1.0
        p = opportunity.model_probability
        kelly_full = max(0.0, (p * b - (1.0 - p)) / b) if b > 0 else 0.0
        stake_pct = kelly_full * policy.kelly_fraction

        # Anti-Martingale conservative dampening after 3+ consecutive losses
        if state.consecutive_losses >= 3:
            stake_pct *= 0.65

        remaining_exposure_room = max(0.0, policy.max_daily_exposure_pct - exposure_pct)
        stake_pct = min(stake_pct, policy.max_stake_pct, remaining_exposure_room)
        stake_amount = round(bankroll * stake_pct, 2)

        if stake_amount <= 0:
            return RiskAssessmentResult(
                approved=False,
                risk_level=RiskLevel.BLOCKED,
                recommended_stake_pct=0.0,
                recommended_stake_amount=0.0,
                current_bankroll=bankroll,
                current_exposure_pct=round(exposure_pct, 4),
                daily_pnl_pct=round(daily_pnl_pct, 4),
                consecutive_losses=state.consecutive_losses,
                reasons=["Calculated Fractional Kelly stake is zero."],
            )

        risk_level = (
            RiskLevel.LOW
            if (stake_pct <= 0.015 and opportunity.decimal_odds <= 2.50)
            else (RiskLevel.MODERATE if opportunity.decimal_odds <= 3.60 else RiskLevel.HIGH)
        )

        return RiskAssessmentResult(
            approved=True,
            risk_level=risk_level,
            recommended_stake_pct=round(stake_pct, 4),
            recommended_stake_amount=stake_amount,
            current_bankroll=bankroll,
            current_exposure_pct=round(exposure_pct, 4),
            daily_pnl_pct=round(daily_pnl_pct, 4),
            consecutive_losses=state.consecutive_losses,
            reasons=[
                f"Approved under {policy.kelly_fraction*100:.0f}% Fractional Kelly ({stake_pct*100:.2f}% of bankroll).",
                f"Positive Expected Value +{opportunity.expected_value*100:.2f}% with confidence {opportunity.confidence_score*100:.1f}%.",
            ],
        )
