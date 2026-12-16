"""Clean Architecture Ports (Abstract Interfaces) decoupling Domain from Infrastructure."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from app.domain.entities.models import (
    MatchDecisionReport,
    MatchEntity,
    ValueOpportunity,
)


class SportsDataCollectorPort(ABC):
    """Port for external sports fixtures, standings, stats, and odds collectors."""

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Human-readable identifier of the data provider."""

    @abstractmethod
    async def fetch_matches(self, days_ahead: int = 7, days_back: int = 2) -> list[MatchEntity]:
        """Collect verified upcoming, live, and recently finished matches."""


class ExecutionGatewayPort(ABC):
    """Port for bet/order execution adapters (Paper, Betway Assisted Queue, Official API)."""

    @property
    @abstractmethod
    def mode_name(self) -> str:
        """Execution mode identifier."""

    @abstractmethod
    async def submit_opportunity(
        self,
        match: MatchEntity,
        opportunity: ValueOpportunity,
        decision: MatchDecisionReport,
    ) -> dict[str, Any]:
        """Submit or queue an approved opportunity according to execution policy."""
