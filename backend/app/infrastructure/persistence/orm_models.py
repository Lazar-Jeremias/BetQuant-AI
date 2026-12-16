"""ORM Persistence Schema for Fixtures, Odds History, Agent Decisions, Orders & Admin Settings."""

from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.persistence.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MatchORM(Base):
    __tablename__ = "matches"

    match_id: Mapped[str] = mapped_column(String(96), primary_key=True)
    external_id: Mapped[str] = mapped_column(String(96), index=True)
    sport: Mapped[str] = mapped_column(String(32), index=True)
    competition: Mapped[str] = mapped_column(String(128), index=True)
    competition_code: Mapped[str] = mapped_column(String(64), index=True)
    country: Mapped[str] = mapped_column(String(64), default="International")
    home_team: Mapped[str] = mapped_column(String(128), index=True)
    away_team: Mapped[str] = mapped_column(String(128), index=True)
    kickoff_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    status: Mapped[str] = mapped_column(String(32), index=True)
    status_detail: Mapped[str] = mapped_column(String(64), default="")
    home_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    away_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    venue: Mapped[str] = mapped_column(String(160), default="")
    home_stats_json: Mapped[str] = mapped_column(Text, default="{}")
    away_stats_json: Mapped[str] = mapped_column(Text, default="{}")
    h2h_json: Mapped[str] = mapped_column(Text, default="[]")
    odds_json: Mapped[str] = mapped_column(Text, default="[]")
    source: Mapped[str] = mapped_column(String(96))
    quality_status: Mapped[str] = mapped_column(String(32), default="VERIFIED")
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class OddsHistoryORM(Base):
    __tablename__ = "odds_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[str] = mapped_column(String(96), index=True)
    bookmaker: Mapped[str] = mapped_column(String(64), index=True)
    market: Mapped[str] = mapped_column(String(64), index=True)
    selection: Mapped[str] = mapped_column(String(64))
    decimal_odds: Mapped[float] = mapped_column(Float)
    open_decimal_odds: Mapped[float | None] = mapped_column(Float, nullable=True)
    implied_probability: Mapped[float] = mapped_column(Float, default=0.0)
    fair_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    bookmaker_margin: Mapped[float | None] = mapped_column(Float, nullable=True)
    movement_pct: Mapped[float] = mapped_column(Float, default=0.0)
    source: Mapped[str] = mapped_column(String(96), default="Public Feed")
    bookmaker_url: Mapped[str] = mapped_column(String(512), default="")
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)


class PredictionORM(Base):
    __tablename__ = "predictions"

    match_id: Mapped[str] = mapped_column(String(96), primary_key=True)
    home_team: Mapped[str] = mapped_column(String(128))
    away_team: Mapped[str] = mapped_column(String(128))
    competition: Mapped[str] = mapped_column(String(128))
    kickoff_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    recommendation_code: Mapped[str] = mapped_column(String(48), index=True)
    headline: Mapped[str] = mapped_column(String(256))
    consensus_confidence: Mapped[float] = mapped_column(Float, default=0.5)
    best_ev: Mapped[float] = mapped_column(Float, default=0.0)
    math_prediction_json: Mapped[str] = mapped_column(Text, default="{}")
    best_opportunity_json: Mapped[str] = mapped_column(Text, default="null")
    evaluated_markets_json: Mapped[str] = mapped_column(Text, default="[]")
    risk_assessment_json: Mapped[str] = mapped_column(Text, default="{}")
    agent_reports_json: Mapped[str] = mapped_column(Text, default="[]")
    conflicts_json: Mapped[str] = mapped_column(Text, default="[]")
    missing_info_json: Mapped[str] = mapped_column(Text, default="[]")
    supporting_evidence_json: Mapped[str] = mapped_column(Text, default="[]")
    is_audited: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    actual_outcome: Mapped[str | None] = mapped_column(String(32), nullable=True)
    brier_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    log_loss: Mapped[float | None] = mapped_column(Float, nullable=True)
    top_pick_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ExecutionOrderORM(Base):
    __tablename__ = "execution_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[str] = mapped_column(String(96), index=True)
    home_team: Mapped[str] = mapped_column(String(128))
    away_team: Mapped[str] = mapped_column(String(128))
    competition: Mapped[str] = mapped_column(String(128))
    kickoff_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    market: Mapped[str] = mapped_column(String(64))
    selection: Mapped[str] = mapped_column(String(64))
    bookmaker: Mapped[str] = mapped_column(String(64))
    bookmaker_url: Mapped[str] = mapped_column(String(512), default="")
    execution_mode: Mapped[str] = mapped_column(String(32), index=True)
    status: Mapped[str] = mapped_column(String(32), index=True)
    decimal_odds: Mapped[float] = mapped_column(Float)
    closing_odds: Mapped[float | None] = mapped_column(Float, nullable=True)
    model_probability: Mapped[float] = mapped_column(Float)
    expected_value: Mapped[float] = mapped_column(Float)
    stake_pct: Mapped[float] = mapped_column(Float)
    stake_amount: Mapped[float] = mapped_column(Float)
    potential_payout: Mapped[float] = mapped_column(Float)
    realized_pnl: Mapped[float] = mapped_column(Float, default=0.0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AgentStateORM(Base):
    __tablename__ = "agent_states"

    agent_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    agent_name: Mapped[str] = mapped_column(String(128))
    role: Mapped[str] = mapped_column(String(256))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(32), default="IDLE")
    current_task: Mapped[str] = mapped_column(String(256), default="Awaiting workflow cycle")
    last_execution: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_duration_ms: Mapped[float] = mapped_column(Float, default=0.0)
    analyses_count: Mapped[int] = mapped_column(Integer, default=0)
    errors_count: Mapped[int] = mapped_column(Integer, default=0)
    last_result_summary: Mapped[str] = mapped_column(Text, default="")


class SystemConfigORM(Base):
    __tablename__ = "system_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    execution_mode: Mapped[str] = mapped_column(String(32), default="AUTONOMOUS_PAPER")
    currency: Mapped[str] = mapped_column(String(16), default="MZN")
    initial_bankroll: Mapped[float] = mapped_column(Float, default=50000.0)
    current_bankroll: Mapped[float] = mapped_column(Float, default=50000.0)
    kelly_fraction: Mapped[float] = mapped_column(Float, default=0.25)
    max_stake_pct: Mapped[float] = mapped_column(Float, default=0.03)
    max_daily_exposure_pct: Mapped[float] = mapped_column(Float, default=0.12)
    daily_stop_loss_pct: Mapped[float] = mapped_column(Float, default=0.08)
    weekly_stop_loss_pct: Mapped[float] = mapped_column(Float, default=0.15)
    max_consecutive_losses: Mapped[int] = mapped_column(Integer, default=5)
    min_expected_value: Mapped[float] = mapped_column(Float, default=0.03)
    min_confidence_score: Mapped[float] = mapped_column(Float, default=0.58)
    kill_switch_active: Mapped[bool] = mapped_column(Boolean, default=False)
    scheduler_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    sync_interval_minutes: Mapped[int] = mapped_column(Integer, default=15)
    agent_cycle_minutes: Mapped[int] = mapped_column(Integer, default=10)
    bookmaker_name: Mapped[str] = mapped_column(String(64), default="Betway Mozambique")
    bookmaker_target_url: Mapped[str] = mapped_column(
        String(512),
        default="https://www.betway.co.mz/?btag=P60801-PR1232-CM30410-TS196077",
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AuditLogORM(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category: Mapped[str] = mapped_column(String(48), index=True)  # AGENT, RISK, EXECUTION, DATA, ADMIN
    level: Mapped[str] = mapped_column(String(16), default="INFO")  # INFO, WARN, ERROR
    actor: Mapped[str] = mapped_column(String(96), default="System")
    message: Mapped[str] = mapped_column(String(512))
    details_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
