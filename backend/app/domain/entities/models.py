"""Pure Domain Entities and Value Objects for BetQuant AI (Clean Architecture)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SportType(str, Enum):
    FOOTBALL = "FOOTBALL"
    BASKETBALL = "BASKETBALL"
    TENNIS = "TENNIS"


class MatchStatus(str, Enum):
    SCHEDULED = "SCHEDULED"
    STARTING_SOON = "STARTING_SOON"
    LIVE = "LIVE"
    FINISHED = "FINISHED"
    POSTPONED = "POSTPONED"
    CANCELLED = "CANCELLED"


class DataQualityStatus(str, Enum):
    VERIFIED = "VERIFIED"
    PARTIAL = "PARTIAL"
    DEGRADED = "DEGRADED"
    UNAVAILABLE = "UNAVAILABLE"


class AgentStatus(str, Enum):
    IDLE = "IDLE"
    WORKING = "WORKING"
    ANALYSING = "ANALYSING"
    WAITING = "WAITING"
    COMPLETED = "COMPLETED"
    ERROR = "ERROR"
    DISABLED = "DISABLED"


class ExecutionMode(str, Enum):
    AUTONOMOUS_PAPER = "AUTONOMOUS_PAPER"
    BETWAY_ASSISTED = "BETWAY_ASSISTED"
    OFFICIAL_API = "OFFICIAL_API"


class OrderStatus(str, Enum):
    QUEUED_FOR_APPROVAL = "QUEUED_FOR_APPROVAL"
    EXECUTED_PAPER = "EXECUTED_PAPER"
    EXECUTED_API = "EXECUTED_API"
    APPROVED_MANUAL = "APPROVED_MANUAL"
    REJECTED_MANUAL = "REJECTED_MANUAL"
    REJECTED_BY_RISK = "REJECTED_BY_RISK"
    SETTLED_WON = "SETTLED_WON"
    SETTLED_LOST = "SETTLED_LOST"
    VOID = "VOID"


class RiskLevel(str, Enum):
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    BLOCKED = "BLOCKED"


@dataclass
class DataProvenance:
    """Mandatory audit & quality metadata attached to every collected record."""

    source: str
    collected_at: datetime
    match_identifier: str
    quality_status: DataQualityStatus
    last_updated: datetime
    notes: list[str] = field(default_factory=list)


@dataclass
class TeamStatsSnapshot:
    """Real statistical profile of a team or player from verified standings/results."""

    team_id: str
    team_name: str
    played: int = 0
    wins: int = 0
    draws: int = 0
    losses: int = 0
    goals_for: int = 0
    goals_against: int = 0
    points: int = 0
    league_position: int | None = None
    recent_form: str = ""  # e.g., "WWDLW"
    home_played: int = 0
    home_goals_for: int = 0
    home_goals_against: int = 0
    away_played: int = 0
    away_goals_for: int = 0
    away_goals_against: int = 0
    elo_rating: float = 1500.0
    injuries_unavailable: list[str] = field(default_factory=list)
    starting_lineup: list[str] = field(default_factory=list)
    lineup_confirmed: bool = False
    recent_matches: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class OddsQuote:
    """Bookmaker market quote with opening & current odds for movement tracking."""

    bookmaker: str
    market: str  # e.g. "1X2", "OVER_UNDER_2.5", "BTTS", "MONEYLINE"
    selection: str  # e.g. "HOME", "DRAW", "AWAY", "OVER_2.5", "UNDER_2.5", "BTTS_YES"
    decimal_odds: float
    open_decimal_odds: float | None = None
    implied_probability: float = 0.0
    fair_probability: float | None = None
    bookmaker_margin: float | None = None
    movement_pct: float = 0.0
    source: str = "Public Feed"
    bookmaker_url: str = ""
    recorded_at: datetime = field(default_factory=utc_now)


@dataclass
class HeadToHeadRecord:
    date_utc: str
    competition: str
    home_team: str
    away_team: str
    home_score: int
    away_score: int


@dataclass
class MatchEntity:
    """Core sporting event entity across Football, Basketball, Tennis, etc."""

    match_id: str
    external_id: str
    sport: SportType
    competition: str
    competition_code: str
    country: str
    home_team: str
    away_team: str
    kickoff_utc: datetime
    status: MatchStatus
    provenance: DataProvenance
    home_score: int | None = None
    away_score: int | None = None
    status_detail: str = ""
    venue: str = ""
    home_stats: TeamStatsSnapshot | None = None
    away_stats: TeamStatsSnapshot | None = None
    h2h_records: list[HeadToHeadRecord] = field(default_factory=list)
    odds_quotes: list[OddsQuote] = field(default_factory=list)


@dataclass
class MathematicalPrediction:
    """Transparent quantitative output from Poisson, Dixon-Coles, Bayesian & Monte Carlo."""

    match_id: str
    sport: SportType
    expected_home_score: float
    expected_away_score: float
    expected_total_score: float
    p_home_win: float
    p_draw: float
    p_away_win: float
    p_over_05: float = 0.0
    p_over_15: float = 0.0
    p_over_25: float = 0.0
    p_over_35: float = 0.0
    p_under_25: float = 0.0
    p_under_35: float = 0.0
    p_btts_yes: float = 0.0
    p_btts_no: float = 0.0
    p_first_goal_home: float = 0.0
    p_first_goal_away: float = 0.0
    p_no_goal: float = 0.0
    p_first_half_over_05: float = 0.0
    p_second_half_over_05: float = 0.0
    exact_score_matrix: dict[str, float] = field(default_factory=dict)
    top_exact_scores: list[dict[str, Any]] = field(default_factory=list)
    dixon_coles_rho: float = -0.06
    bayesian_shrinkage_weight: float = 1.0
    monte_carlo_runs: int = 10000
    monte_carlo_home_win: float = 0.0
    monte_carlo_over_25: float = 0.0
    model_confidence: float = 0.5
    methodology: list[str] = field(default_factory=list)


@dataclass
class ValueOpportunity:
    """Identified +EV or comparative market pricing analysis."""

    match_id: str
    market: str
    selection: str
    bookmaker: str
    decimal_odds: float
    open_decimal_odds: float | None
    implied_probability: float
    fair_market_probability: float | None
    model_probability: float
    expected_value: float  # (model_prob * decimal_odds) - 1
    edge_pct: float  # model_prob - implied_prob
    confidence_score: float
    kelly_full_fraction: float
    recommended_stake_pct: float
    recommended_stake_amount: float
    risk_level: RiskLevel
    is_positive_ev: bool
    bookmaker_url: str = ""
    notes: str = ""


@dataclass
class AgentExecutionReport:
    """Structured output produced by each specialized intelligence agent."""

    agent_id: str
    agent_name: str
    role: str
    status: AgentStatus
    summary: str
    metrics: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    missing_information: list[str] = field(default_factory=list)
    execution_ms: float = 0.0
    executed_at: datetime = field(default_factory=utc_now)


@dataclass
class RiskAssessmentResult:
    """Verdict produced by the conservative Risk Management Agent."""

    approved: bool
    risk_level: RiskLevel
    recommended_stake_pct: float
    recommended_stake_amount: float
    current_bankroll: float
    current_exposure_pct: float
    daily_pnl_pct: float
    consecutive_losses: int
    reasons: list[str] = field(default_factory=list)


@dataclass
class MatchDecisionReport:
    """Final multi-agent consensus report for a match."""

    match_id: str
    home_team: str
    away_team: str
    competition: str
    kickoff_utc: datetime
    recommendation_code: str  # "VALUE_OPPORTUNITY" or "NO_BET"
    headline: str  # e.g. "NO BET — INSUFFICIENT STATISTICAL EVIDENCE"
    math_prediction: MathematicalPrediction
    best_opportunity: ValueOpportunity | None
    evaluated_markets: list[ValueOpportunity]
    risk_assessment: RiskAssessmentResult
    agent_reports: list[AgentExecutionReport]
    consensus_confidence: float
    conflicts_identified: list[str]
    missing_information: list[str]
    supporting_evidence: list[str]
    generated_at: datetime = field(default_factory=utc_now)
