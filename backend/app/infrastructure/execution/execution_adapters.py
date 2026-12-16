"""
Clean Architecture Execution Gateway Adapters.

Supports three operational modes controllable from the Admin Panel:
1. AUTONOMOUS_PAPER: Autonomously executes simulated orders against the platform bankroll
   immediately when +EV & Risk gates approve, settling automatically against real match results.
2. BETWAY_ASSISTED: Queues approved +EV tickets for explicit 1-click human confirmation
   with direct deep-link to Betway Mozambique (no password storage or anti-bot bypass).
3. OFFICIAL_API: Submits orders through an authorized licensed betting exchange / broker REST API
   when OFFICIAL_EXCHANGE_API_URL and OFFICIAL_EXCHANGE_API_TOKEN are configured.
"""

from __future__ import annotations

from typing import Any
import httpx

from app.config import get_settings
from app.domain.entities.models import (
    ExecutionMode,
    MatchDecisionReport,
    MatchEntity,
    OrderStatus,
    ValueOpportunity,
)
from app.domain.ports.interfaces import ExecutionGatewayPort


class AutonomousPaperExecutionAdapter(ExecutionGatewayPort):
    """Executes virtual bankroll tickets autonomously 24/7 as soon as approved by Risk Agent."""

    @property
    def mode_name(self) -> str:
        return ExecutionMode.AUTONOMOUS_PAPER.value

    async def submit_opportunity(
        self,
        match: MatchEntity,
        opportunity: ValueOpportunity,
        decision: MatchDecisionReport,
    ) -> dict[str, Any]:
        stake = decision.risk_assessment.recommended_stake_amount
        return {
            "execution_mode": self.mode_name,
            "status": OrderStatus.EXECUTED_PAPER.value,
            "stake_amount": stake,
            "stake_pct": decision.risk_assessment.recommended_stake_pct,
            "potential_payout": round(stake * opportunity.decimal_odds, 2),
            "notes": (
                f"Autonomous Paper Execution approved by Chief & Risk Agents "
                f"(EV +{opportunity.expected_value*100:.2f}%, Conf {decision.consensus_confidence*100:.1f}%)."
            ),
        }


class BetwayAssistedQueueAdapter(ExecutionGatewayPort):
    """Queues ticket for human approval & provides 1-click Betway Mozambique review link."""

    @property
    def mode_name(self) -> str:
        return ExecutionMode.BETWAY_ASSISTED.value

    async def submit_opportunity(
        self,
        match: MatchEntity,
        opportunity: ValueOpportunity,
        decision: MatchDecisionReport,
    ) -> dict[str, Any]:
        stake = decision.risk_assessment.recommended_stake_amount
        return {
            "execution_mode": self.mode_name,
            "status": OrderStatus.QUEUED_FOR_APPROVAL.value,
            "stake_amount": stake,
            "stake_pct": decision.risk_assessment.recommended_stake_pct,
            "potential_payout": round(stake * opportunity.decimal_odds, 2),
            "notes": (
                "Queued for explicit human review on Betway Mozambique "
                "(no automated bookmaker account manipulation)."
            ),
        }


class OfficialExchangeApiAdapter(ExecutionGatewayPort):
    """Submits orders only to authorized licensed betting exchange REST APIs via official token."""

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def mode_name(self) -> str:
        return ExecutionMode.OFFICIAL_API.value

    async def submit_opportunity(
        self,
        match: MatchEntity,
        opportunity: ValueOpportunity,
        decision: MatchDecisionReport,
    ) -> dict[str, Any]:
        stake = decision.risk_assessment.recommended_stake_amount
        api_url = self.settings.official_exchange_api_url.strip()
        api_token = self.settings.official_exchange_api_token.strip()

        if not api_url or not api_token:
            return {
                "execution_mode": self.mode_name,
                "status": OrderStatus.QUEUED_FOR_APPROVAL.value,
                "stake_amount": stake,
                "stake_pct": decision.risk_assessment.recommended_stake_pct,
                "potential_payout": round(stake * opportunity.decimal_odds, 2),
                "notes": (
                    "OFFICIAL_EXCHANGE_API_URL/TOKEN not configured; safely routed to Human Approval Queue."
                ),
            }

        payload = {
            "match_id": match.match_id,
            "home_team": match.home_team,
            "away_team": match.away_team,
            "market": opportunity.market,
            "selection": opportunity.selection,
            "min_decimal_odds": opportunity.decimal_odds,
            "stake": stake,
        }
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    api_url,
                    json=payload,
                    headers={"Authorization": f"Bearer {api_token}"},
                )
            if resp.status_code in (200, 201):
                return {
                    "execution_mode": self.mode_name,
                    "status": OrderStatus.EXECUTED_API.value,
                    "stake_amount": stake,
                    "stake_pct": decision.risk_assessment.recommended_stake_pct,
                    "potential_payout": round(stake * opportunity.decimal_odds, 2),
                    "notes": f"Executed via authorized Exchange API (HTTP {resp.status_code}).",
                }
            return {
                "execution_mode": self.mode_name,
                "status": OrderStatus.QUEUED_FOR_APPROVAL.value,
                "stake_amount": stake,
                "stake_pct": decision.risk_assessment.recommended_stake_pct,
                "potential_payout": round(stake * opportunity.decimal_odds, 2),
                "notes": f"Exchange API returned HTTP {resp.status_code}; fallback to Human Approval Queue.",
            }
        except Exception as exc:
            return {
                "execution_mode": self.mode_name,
                "status": OrderStatus.QUEUED_FOR_APPROVAL.value,
                "stake_amount": stake,
                "stake_pct": decision.risk_assessment.recommended_stake_pct,
                "potential_payout": round(stake * opportunity.decimal_odds, 2),
                "notes": f"Exchange API unreachable ({type(exc).__name__}); fallback to Human Approval Queue.",
            }


def get_execution_adapter(mode: str) -> ExecutionGatewayPort:
    normalized = (mode or "").upper()
    if normalized == ExecutionMode.BETWAY_ASSISTED.value:
        return BetwayAssistedQueueAdapter()
    if normalized == ExecutionMode.OFFICIAL_API.value:
        return OfficialExchangeApiAdapter()
    return AutonomousPaperExecutionAdapter()
