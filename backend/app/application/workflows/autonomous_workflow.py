"""
Autonomous Multi-Agent Workflow & Application Orchestration Service.

Coordinates end-to-end platform execution:
1. Bootstraps default SystemConfigORM and 12 specialized AgentStateORM records.
2. Collects verified live, upcoming, and finished sports fixtures & market odds.
3. Audits completed predictions (Brier Score, Log Loss, Accuracy) and settles open orders.
4. Runs the 12-agent consensus pipeline across upcoming fixtures.
5. Dispatches approved +EV opportunities through the active ExecutionGatewayPort
   (AUTONOMOUS_PAPER, BETWAY_ASSISTED, or OFFICIAL_API) while enforcing anti-duplicate
   and conservative risk circuit breakers.
"""

from __future__ import annotations

import asyncio
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
import json
import math
import time
from typing import Any

from sqlalchemy.orm import Session

from app.application.agents.specialized_agents import (
    AGENT_SPECIFICATIONS,
    MultiAgentOrchestrator,
)
from app.config import get_settings
from app.domain.entities.models import (
    AgentStatus,
    DataProvenance,
    DataQualityStatus,
    HeadToHeadRecord,
    MatchEntity,
    MatchStatus,
    OddsQuote,
    OrderStatus,
    SportType,
    TeamStatsSnapshot,
    utc_now,
)
from app.domain.services.backtesting_engine import ChronologicalBacktester
from app.domain.services.quantitative_engine import QuantitativeEngine
from app.domain.services.risk_engine import BankrollState, RiskPolicyConfig
from app.infrastructure.collectors.multi_source_collector import (
    MultiSourceSportsCollector,
)
from app.infrastructure.execution.execution_adapters import get_execution_adapter
from app.infrastructure.persistence.database import Base, SessionLocal, engine
from app.infrastructure.persistence.orm_models import (
    AgentStateORM,
    AuditLogORM,
    ExecutionOrderORM,
    MatchORM,
    OddsHistoryORM,
    PredictionORM,
    SystemConfigORM,
)
from app.presentation.ws.connection_manager import event_bus


def _json_default(obj: Any) -> Any:
    if isinstance(obj, datetime):
        return obj.isoformat()
    if hasattr(obj, "value"):
        return obj.value
    return str(obj)


class AutonomousWorkflowService:
    """Central application workflow coordinating collectors, agents, risk & execution."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.collector = MultiSourceSportsCollector()
        self.quant_engine = QuantitativeEngine()
        self.orchestrator = MultiAgentOrchestrator(quant_engine=self.quant_engine)
        self.backtester = ChronologicalBacktester(engine=self.quant_engine)
        self._cycle_lock = asyncio.Lock()
        self.is_running_cycle = False
        self.last_cycle_at: str | None = None
        self.last_cycle_summary: dict[str, Any] = {}

    def initialize_system(self) -> None:
        """Create tables and seed default configuration + 12 agent state rows."""
        Base.metadata.create_all(bind=engine)
        with SessionLocal() as db:
            cfg = db.get(SystemConfigORM, 1)
            if cfg is None:
                cfg = SystemConfigORM(
                    id=1,
                    execution_mode=self.settings.execution_mode,
                    currency=self.settings.default_currency,
                    initial_bankroll=self.settings.initial_bankroll,
                    current_bankroll=self.settings.initial_bankroll,
                    kelly_fraction=self.settings.kelly_fraction,
                    max_stake_pct=self.settings.max_stake_pct,
                    max_daily_exposure_pct=self.settings.max_daily_exposure_pct,
                    daily_stop_loss_pct=self.settings.daily_stop_loss_pct,
                    weekly_stop_loss_pct=self.settings.weekly_stop_loss_pct,
                    max_consecutive_losses=self.settings.max_consecutive_losses,
                    min_expected_value=self.settings.min_expected_value,
                    min_confidence_score=self.settings.min_confidence_score,
                    kill_switch_active=False,
                    scheduler_enabled=self.settings.scheduler_auto_start,
                    sync_interval_minutes=self.settings.scheduler_sync_interval_minutes,
                    agent_cycle_minutes=self.settings.scheduler_agent_cycle_minutes,
                    bookmaker_name=self.settings.bookmaker_name,
                    bookmaker_target_url=self.settings.bookmaker_target_url,
                )
                db.add(cfg)

            for spec in AGENT_SPECIFICATIONS:
                existing = db.get(AgentStateORM, spec["agent_id"])
                if existing is None:
                    db.add(
                        AgentStateORM(
                            agent_id=spec["agent_id"],
                            agent_name=spec["agent_name"],
                            role=spec["role"],
                            enabled=True,
                            status=AgentStatus.IDLE.value,
                            current_task="Ready for scheduled workflow cycle",
                        )
                    )
            db.commit()

    def log_audit(
        self,
        db: Session,
        category: str,
        message: str,
        level: str = "INFO",
        actor: str = "AutonomousWorkflow",
        details: dict[str, Any] | None = None,
    ) -> None:
        db.add(
            AuditLogORM(
                category=category,
                level=level,
                actor=actor,
                message=message,
                details_json=json.dumps(details or {}, default=_json_default),
                created_at=utc_now(),
            )
        )

    async def execute_full_cycle(self, trigger_source: str = "Scheduler") -> dict[str, Any]:
        """Run complete data sync -> performance audit -> 12-agent analysis -> autonomous execution."""
        if self._cycle_lock.locked():
            return {"status": "ALREADY_RUNNING", "last_summary": self.last_cycle_summary}

        async with self._cycle_lock:
            self.is_running_cycle = True
            t0 = time.perf_counter()
            try:
                await event_bus.broadcast(
                    "WORKFLOW_STARTED",
                    f"Autonomous Multi-Agent Cycle started ({trigger_source})",
                )
                # 1. Collect multi-source fixtures & odds
                collected_matches = await self.collector.fetch_matches(days_ahead=7, days_back=2)

                with SessionLocal() as db:
                    cfg = db.get(SystemConfigORM, 1)
                    assert cfg is not None

                    upserted = self._persist_collected_matches(db, collected_matches)
                    settled_info = self._run_performance_auditor(db, cfg)
                    analysis_info = await self._run_agents_and_execution(db, cfg)

                    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                    summary = {
                        "trigger": trigger_source,
                        "executed_at": utc_now().isoformat(),
                        "duration_ms": elapsed_ms,
                        "fixtures_synced": upserted,
                        "matches_analyzed": analysis_info["analyzed"],
                        "value_opportunities_found": analysis_info["value_found"],
                        "orders_dispatched": analysis_info["orders_created"],
                        "predictions_audited": settled_info["predictions_audited"],
                        "orders_settled": settled_info["orders_settled"],
                        "execution_mode": cfg.execution_mode,
                        "bankroll": round(cfg.current_bankroll, 2),
                    }
                    self.log_audit(
                        db,
                        category="WORKFLOW",
                        message=(
                            f"Cycle completed ({trigger_source}): {upserted} synced, "
                            f"{analysis_info['analyzed']} analyzed, {analysis_info['value_found']} +EV, "
                            f"{analysis_info['orders_created']} orders ({cfg.execution_mode})."
                        ),
                        details=summary,
                    )
                    db.commit()

                self.last_cycle_at = summary["executed_at"]
                self.last_cycle_summary = summary
                await event_bus.broadcast(
                    "WORKFLOW_COMPLETED",
                    f"Cycle done: {analysis_info['value_found']} +EV found, {analysis_info['orders_created']} orders",
                    summary,
                )
                return summary
            except Exception as exc:
                with SessionLocal() as db:
                    self.log_audit(
                        db,
                        category="WORKFLOW",
                        level="ERROR",
                        message=f"Workflow cycle error: {exc}",
                    )
                    db.commit()
                return {"status": "ERROR", "error": str(exc)}
            finally:
                self.is_running_cycle = False

    def _persist_collected_matches(self, db: Session, entities: list[MatchEntity]) -> int:
        count = 0
        for ent in entities:
            existing = db.get(MatchORM, ent.match_id)
            # Preserve any manual Betway Mozambique odds entered by operator
            manual_quotes: list[dict[str, Any]] = []
            if existing and existing.odds_json:
                try:
                    prev_odds = json.loads(existing.odds_json)
                    manual_quotes = [q for q in prev_odds if q.get("source") == "Manual Betway MZ Entry"]
                except Exception:
                    manual_quotes = []

            fresh_quotes = [asdict(q) for q in ent.odds_quotes]
            combined_quotes = manual_quotes + fresh_quotes

            if existing is None:
                row = MatchORM(
                    match_id=ent.match_id,
                    external_id=ent.external_id,
                    sport=ent.sport.value,
                    competition=ent.competition,
                    competition_code=ent.competition_code,
                    country=ent.country,
                    home_team=ent.home_team,
                    away_team=ent.away_team,
                    kickoff_utc=ent.kickoff_utc,
                    status=ent.status.value,
                    status_detail=ent.status_detail,
                    home_score=ent.home_score,
                    away_score=ent.away_score,
                    venue=ent.venue,
                    home_stats_json=json.dumps(asdict(ent.home_stats) if ent.home_stats else {}, default=_json_default),
                    away_stats_json=json.dumps(asdict(ent.away_stats) if ent.away_stats else {}, default=_json_default),
                    h2h_json=json.dumps([asdict(h) for h in ent.h2h_records], default=_json_default),
                    odds_json=json.dumps(combined_quotes, default=_json_default),
                    source=ent.provenance.source,
                    quality_status=ent.provenance.quality_status.value,
                    collected_at=ent.provenance.collected_at,
                    last_updated=utc_now(),
                )
                db.add(row)
            else:
                existing.status = ent.status.value
                existing.status_detail = ent.status_detail
                existing.kickoff_utc = ent.kickoff_utc
                existing.home_score = ent.home_score
                existing.away_score = ent.away_score
                existing.venue = ent.venue or existing.venue
                existing.home_stats_json = json.dumps(asdict(ent.home_stats) if ent.home_stats else {}, default=_json_default)
                existing.away_stats_json = json.dumps(asdict(ent.away_stats) if ent.away_stats else {}, default=_json_default)
                if combined_quotes:
                    existing.odds_json = json.dumps(combined_quotes, default=_json_default)
                existing.quality_status = ent.provenance.quality_status.value
                existing.last_updated = utc_now()

            # Append snapshot to OddsHistoryORM if odds changed or new
            for q in ent.odds_quotes:
                last_hist = (
                    db.query(OddsHistoryORM)
                    .filter(
                        OddsHistoryORM.match_id == ent.match_id,
                        OddsHistoryORM.bookmaker == q.bookmaker,
                        OddsHistoryORM.market == q.market,
                        OddsHistoryORM.selection == q.selection,
                    )
                    .order_by(OddsHistoryORM.id.desc())
                    .first()
                )
                if last_hist is None or abs(last_hist.decimal_odds - q.decimal_odds) >= 0.01:
                    mov = 0.0
                    if q.open_decimal_odds and q.open_decimal_odds > 1.0:
                        mov = round(((q.decimal_odds - q.open_decimal_odds) / q.open_decimal_odds) * 100.0, 2)
                    db.add(
                        OddsHistoryORM(
                            match_id=ent.match_id,
                            bookmaker=q.bookmaker,
                            market=q.market,
                            selection=q.selection,
                            decimal_odds=q.decimal_odds,
                            open_decimal_odds=q.open_decimal_odds,
                            implied_probability=round(1.0 / q.decimal_odds, 4),
                            movement_pct=mov,
                            source=q.source,
                            bookmaker_url=q.bookmaker_url,
                            recorded_at=utc_now(),
                        )
                    )
            count += 1
        db.flush()
        return count

    def orm_to_entity(self, row: MatchORM) -> MatchEntity:
        h_dict = json.loads(row.home_stats_json or "{}")
        a_dict = json.loads(row.away_stats_json or "{}")
        odds_list = json.loads(row.odds_json or "[]")
        h2h_list = json.loads(row.h2h_json or "[]")

        home_stats = TeamStatsSnapshot(**h_dict) if h_dict.get("team_name") else None
        away_stats = TeamStatsSnapshot(**a_dict) if a_dict.get("team_name") else None

        parsed_odds: list[OddsQuote] = []
        for q in odds_list:
            rec_at = q.get("recorded_at")
            if isinstance(rec_at, str):
                try:
                    rec_dt = datetime.fromisoformat(rec_at.replace("Z", "+00:00"))
                except Exception:
                    rec_dt = utc_now()
            else:
                rec_dt = utc_now()
            parsed_odds.append(
                OddsQuote(
                    bookmaker=q.get("bookmaker", "Bookmaker"),
                    market=q.get("market", "1X2"),
                    selection=q.get("selection", "HOME"),
                    decimal_odds=float(q.get("decimal_odds", 1.0)),
                    open_decimal_odds=float(q["open_decimal_odds"]) if q.get("open_decimal_odds") else None,
                    implied_probability=float(q.get("implied_probability", 0.0)),
                    fair_probability=float(q["fair_probability"]) if q.get("fair_probability") else None,
                    bookmaker_margin=float(q["bookmaker_margin"]) if q.get("bookmaker_margin") else None,
                    movement_pct=float(q.get("movement_pct", 0.0)),
                    source=q.get("source", "Public Feed"),
                    bookmaker_url=q.get("bookmaker_url", ""),
                    recorded_at=rec_dt,
                )
            )

        kickoff = row.kickoff_utc
        if kickoff.tzinfo is None:
            kickoff = kickoff.replace(tzinfo=timezone.utc)

        return MatchEntity(
            match_id=row.match_id,
            external_id=row.external_id,
            sport=SportType(row.sport),
            competition=row.competition,
            competition_code=row.competition_code,
            country=row.country,
            home_team=row.home_team,
            away_team=row.away_team,
            kickoff_utc=kickoff,
            status=MatchStatus(row.status),
            status_detail=row.status_detail,
            home_score=row.home_score,
            away_score=row.away_score,
            venue=row.venue,
            home_stats=home_stats,
            away_stats=away_stats,
            h2h_records=[HeadToHeadRecord(**item) for item in h2h_list],
            odds_quotes=parsed_odds,
            provenance=DataProvenance(
                source=row.source,
                collected_at=row.collected_at,
                match_identifier=row.match_id,
                quality_status=DataQualityStatus(row.quality_status),
                last_updated=row.last_updated,
            ),
        )

    def _compute_bankroll_state(self, db: Session, cfg: SystemConfigORM) -> BankrollState:
        now = utc_now()
        day_ago = now - timedelta(days=1)
        week_ago = now - timedelta(days=7)

        active_orders = (
            db.query(ExecutionOrderORM)
            .filter(
                ExecutionOrderORM.status.in_(
                    [
                        OrderStatus.EXECUTED_PAPER.value,
                        OrderStatus.EXECUTED_API.value,
                        OrderStatus.APPROVED_MANUAL.value,
                    ]
                )
            )
            .all()
        )
        exposure = sum(o.stake_amount for o in active_orders)

        settled_recent = (
            db.query(ExecutionOrderORM)
            .filter(
                ExecutionOrderORM.status.in_(
                    [OrderStatus.SETTLED_WON.value, OrderStatus.SETTLED_LOST.value]
                )
            )
            .order_by(ExecutionOrderORM.settled_at.desc())
            .limit(50)
            .all()
        )

        daily_pnl = 0.0
        weekly_pnl = 0.0
        consec_losses = 0
        counting_streak = True
        for ord_row in settled_recent:
            s_at = ord_row.settled_at
            if s_at and s_at.tzinfo is None:
                s_at = s_at.replace(tzinfo=timezone.utc)
            if s_at and s_at >= day_ago:
                daily_pnl += ord_row.realized_pnl
            if s_at and s_at >= week_ago:
                weekly_pnl += ord_row.realized_pnl
            if counting_streak:
                if ord_row.status == OrderStatus.SETTLED_LOST.value:
                    consec_losses += 1
                else:
                    counting_streak = False

        return BankrollState(
            current_bankroll=cfg.current_bankroll,
            initial_bankroll=cfg.initial_bankroll,
            active_exposure_amount=exposure,
            daily_realized_pnl=daily_pnl,
            weekly_realized_pnl=weekly_pnl,
            consecutive_losses=consec_losses,
            kill_switch_active=cfg.kill_switch_active,
        )

    def _build_risk_policy(self, cfg: SystemConfigORM) -> RiskPolicyConfig:
        return RiskPolicyConfig(
            kelly_fraction=cfg.kelly_fraction,
            max_stake_pct=cfg.max_stake_pct,
            max_daily_exposure_pct=cfg.max_daily_exposure_pct,
            daily_stop_loss_pct=cfg.daily_stop_loss_pct,
            weekly_stop_loss_pct=cfg.weekly_stop_loss_pct,
            max_consecutive_losses=cfg.max_consecutive_losses,
            min_expected_value=cfg.min_expected_value,
            min_confidence_score=cfg.min_confidence_score,
        )

    async def _run_agents_and_execution(self, db: Session, cfg: SystemConfigORM) -> dict[str, int]:
        agent_rows = {a.agent_id: a for a in db.query(AgentStateORM).all()}
        enabled_set = {a_id for a_id, row in agent_rows.items() if row.enabled}

        upcoming_rows = (
            db.query(MatchORM)
            .filter(
                MatchORM.status.in_(
                    [
                        MatchStatus.SCHEDULED.value,
                        MatchStatus.STARTING_SOON.value,
                        MatchStatus.LIVE.value,
                    ]
                )
            )
            .order_by(MatchORM.kickoff_utc.asc())
            .limit(220)
            .all()
        )

        adapter = get_execution_adapter(cfg.execution_mode)
        policy = self._build_risk_policy(cfg)
        analyzed = 0
        value_found = 0
        orders_created = 0

        for m_row in upcoming_rows:
            entity = self.orm_to_entity(m_row)
            bk_state = self._compute_bankroll_state(db, cfg)

            decision = self.orchestrator.analyze_match(
                match=entity,
                bankroll_state=bk_state,
                risk_policy=policy,
                bookmaker_url=cfg.bookmaker_target_url,
                enabled_agents=enabled_set,
            )
            analyzed += 1

            # Update per-agent telemetry in DB
            for rep in decision.agent_reports:
                st_row = agent_rows.get(rep.agent_id)
                if st_row:
                    st_row.status = rep.status.value
                    st_row.current_task = f"Evaluated {entity.home_team} vs {entity.away_team}"
                    st_row.last_execution = rep.executed_at
                    st_row.last_duration_ms = rep.execution_ms
                    if rep.status == AgentStatus.COMPLETED:
                        st_row.analyses_count += 1
                    elif rep.status == AgentStatus.ERROR:
                        st_row.errors_count += 1
                    st_row.last_result_summary = rep.summary[:480]

            # Upsert PredictionORM
            best_ev_val = decision.best_opportunity.expected_value if decision.best_opportunity else 0.0
            pred_row = db.get(PredictionORM, entity.match_id)
            if pred_row is None:
                pred_row = PredictionORM(
                    match_id=entity.match_id,
                    home_team=entity.home_team,
                    away_team=entity.away_team,
                    competition=entity.competition,
                    kickoff_utc=entity.kickoff_utc,
                    recommendation_code=decision.recommendation_code,
                    headline=decision.headline,
                )
                db.add(pred_row)

            pred_row.recommendation_code = decision.recommendation_code
            pred_row.headline = decision.headline
            pred_row.consensus_confidence = decision.consensus_confidence
            pred_row.best_ev = best_ev_val
            pred_row.math_prediction_json = json.dumps(asdict(decision.math_prediction), default=_json_default)
            pred_row.best_opportunity_json = json.dumps(
                asdict(decision.best_opportunity) if decision.best_opportunity else None,
                default=_json_default,
            )
            pred_row.evaluated_markets_json = json.dumps(
                [asdict(o) for o in decision.evaluated_markets], default=_json_default
            )
            pred_row.risk_assessment_json = json.dumps(asdict(decision.risk_assessment), default=_json_default)
            pred_row.agent_reports_json = json.dumps(
                [asdict(r) for r in decision.agent_reports], default=_json_default
            )
            pred_row.conflicts_json = json.dumps(decision.conflicts_identified)
            pred_row.missing_info_json = json.dumps(decision.missing_information)
            pred_row.supporting_evidence_json = json.dumps(decision.supporting_evidence)
            pred_row.generated_at = utc_now()

            if decision.recommendation_code == "VALUE_OPPORTUNITY" and decision.best_opportunity:
                value_found += 1

                # Only dispatch execution on pre-match fixtures without an existing order
                if entity.status in (MatchStatus.SCHEDULED, MatchStatus.STARTING_SOON):
                    existing_order = (
                        db.query(ExecutionOrderORM)
                        .filter(ExecutionOrderORM.match_id == entity.match_id)
                        .first()
                    )
                    if existing_order is None and decision.risk_assessment.approved:
                        opp = decision.best_opportunity
                        exec_res = await adapter.submit_opportunity(entity, opp, decision)
                        new_order = ExecutionOrderORM(
                            match_id=entity.match_id,
                            home_team=entity.home_team,
                            away_team=entity.away_team,
                            competition=entity.competition,
                            kickoff_utc=entity.kickoff_utc,
                            market=opp.market,
                            selection=opp.selection,
                            bookmaker=opp.bookmaker,
                            bookmaker_url=opp.bookmaker_url or cfg.bookmaker_target_url,
                            execution_mode=exec_res["execution_mode"],
                            status=exec_res["status"],
                            decimal_odds=opp.decimal_odds,
                            model_probability=opp.model_probability,
                            expected_value=opp.expected_value,
                            stake_pct=exec_res["stake_pct"],
                            stake_amount=exec_res["stake_amount"],
                            potential_payout=exec_res["potential_payout"],
                            notes=exec_res["notes"],
                            created_at=utc_now(),
                        )
                        db.add(new_order)
                        db.flush()
                        orders_created += 1
                        self.log_audit(
                            db,
                            category="EXECUTION",
                            actor=adapter.mode_name,
                            message=(
                                f"Dispatched {exec_res['status']} on {entity.home_team} vs {entity.away_team}: "
                                f"{opp.market}:{opp.selection} @ {opp.decimal_odds:.2f} | "
                                f"Stake {exec_res['stake_amount']:.2f} {cfg.currency} (EV +{opp.expected_value*100:.2f}%)"
                            ),
                        )

        db.flush()
        return {"analyzed": analyzed, "value_found": value_found, "orders_created": orders_created}

    def _run_performance_auditor(self, db: Session, cfg: SystemConfigORM) -> dict[str, int]:
        """Audit predictions and settle open orders against verified FINISHED match scores."""
        t0 = time.perf_counter()
        auditor_row = db.get(AgentStateORM, "performance_auditor")
        finished_matches = (
            db.query(MatchORM)
            .filter(
                MatchORM.status == MatchStatus.FINISHED.value,
                MatchORM.home_score.isnot(None),
                MatchORM.away_score.isnot(None),
            )
            .all()
        )

        audited_preds = 0
        settled_orders = 0

        for m_row in finished_matches:
            hs = int(m_row.home_score or 0)
            as_ = int(m_row.away_score or 0)
            outcome_1x2 = "HOME" if hs > as_ else ("DRAW" if hs == as_ else "AWAY")

            # 1. Audit PredictionORM (Brier Score & Log Loss)
            pred_row = db.get(PredictionORM, m_row.match_id)
            if pred_row is None:
                # Generate retrospective baseline audit so historical dashboard has real sample metrics
                ent = self.orm_to_entity(m_row)
                mp = self.quant_engine.predict_match(ent)
                pred_row = PredictionORM(
                    match_id=m_row.match_id,
                    home_team=m_row.home_team,
                    away_team=m_row.away_team,
                    competition=m_row.competition,
                    kickoff_utc=m_row.kickoff_utc,
                    recommendation_code="HISTORICAL_AUDIT",
                    headline="Completed match statistical calibration audit",
                    consensus_confidence=mp.model_confidence,
                    math_prediction_json=json.dumps(asdict(mp), default=_json_default),
                )
                db.add(pred_row)

            if not pred_row.is_audited:
                mp_data = json.loads(pred_row.math_prediction_json or "{}")
                ph = float(mp_data.get("p_home_win", 0.34))
                pd = float(mp_data.get("p_draw", 0.33))
                pa = float(mp_data.get("p_away_win", 0.33))
                probs = [ph, pd, pa]
                actual_i = 0 if outcome_1x2 == "HOME" else (1 if outcome_1x2 == "DRAW" else 2)
                ys = [1 if i == actual_i else 0 for i in range(3)]
                brier = sum((p - y) ** 2 for p, y in zip(probs, ys)) / 3.0
                eps_p = min(max(probs[actual_i], 1e-6), 1.0 - 1e-6)
                ll = -math.log(eps_p)
                top_i = max(range(3), key=lambda idx: probs[idx])

                pred_row.is_audited = True
                pred_row.actual_outcome = f"{hs}-{as_} ({outcome_1x2})"
                pred_row.brier_score = round(brier, 4)
                pred_row.log_loss = round(ll, 4)
                pred_row.top_pick_correct = bool(top_i == actual_i)
                audited_preds += 1

            # 2. Settle any active execution orders on this finished match
            open_orders = (
                db.query(ExecutionOrderORM)
                .filter(
                    ExecutionOrderORM.match_id == m_row.match_id,
                    ExecutionOrderORM.status.in_(
                        [
                            OrderStatus.EXECUTED_PAPER.value,
                            OrderStatus.EXECUTED_API.value,
                            OrderStatus.APPROVED_MANUAL.value,
                        ]
                    ),
                )
                .all()
            )
            for ord_row in open_orders:
                won = self._did_selection_win(ord_row.market, ord_row.selection, hs, as_)
                if won:
                    profit = round(ord_row.stake_amount * (ord_row.decimal_odds - 1.0), 2)
                    ord_row.status = OrderStatus.SETTLED_WON.value
                    ord_row.realized_pnl = profit
                    cfg.current_bankroll = round(cfg.current_bankroll + profit, 2)
                else:
                    ord_row.status = OrderStatus.SETTLED_LOST.value
                    ord_row.realized_pnl = round(-ord_row.stake_amount, 2)
                    cfg.current_bankroll = round(max(0.0, cfg.current_bankroll - ord_row.stake_amount), 2)
                ord_row.settled_at = utc_now()
                settled_orders += 1
                self.log_audit(
                    db,
                    category="AUDITOR",
                    actor="PerformanceAuditorAgent",
                    message=(
                        f"Settled order #{ord_row.id} ({m_row.home_team} {hs}-{as_} {m_row.away_team}): "
                        f"{ord_row.status} | PnL {ord_row.realized_pnl:+.2f} {cfg.currency}"
                    ),
                )

        if auditor_row and auditor_row.enabled:
            auditor_row.status = AgentStatus.COMPLETED.value
            auditor_row.current_task = "Audited finished matches & settled bankroll PnL"
            auditor_row.last_execution = utc_now()
            auditor_row.last_duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            auditor_row.analyses_count += audited_preds + settled_orders
            auditor_row.last_result_summary = (
                f"Audited {audited_preds} completed predictions and settled {settled_orders} active orders."
            )

        db.flush()
        return {"predictions_audited": audited_preds, "orders_settled": settled_orders}

    @staticmethod
    def _did_selection_win(market: str, selection: str, home_score: int, away_score: int) -> bool:
        total = home_score + away_score
        sel = selection.upper()
        if market in ("1X2", "MONEYLINE"):
            if sel == "HOME":
                return home_score > away_score
            if sel == "DRAW":
                return home_score == away_score
            if sel == "AWAY":
                return away_score > home_score
        if sel == "OVER_1.5":
            return total > 1
        if sel == "UNDER_1.5":
            return total <= 1
        if sel == "OVER_2.5":
            return total > 2
        if sel == "UNDER_2.5":
            return total <= 2
        if sel == "OVER_3.5":
            return total > 3
        if sel == "UNDER_3.5":
            return total <= 3
        if sel == "BTTS_YES":
            return home_score > 0 and away_score > 0
        if sel == "BTTS_NO":
            return home_score == 0 or away_score == 0
        return False

    def inject_manual_betway_odds(
        self,
        db: Session,
        match_id: str,
        market: str,
        selection: str,
        decimal_odds: float,
        bookmaker: str = "Betway Mozambique",
    ) -> dict[str, Any]:
        """Allow operator to enter/update exact Betway Mozambique odds and immediately re-run 12-agent valuation."""
        m_row = db.get(MatchORM, match_id)
        if m_row is None:
            raise ValueError(f"Match '{match_id}' not found.")

        cfg = db.get(SystemConfigORM, 1)
        assert cfg is not None

        existing_odds = json.loads(m_row.odds_json or "[]")
        existing_odds = [
            q
            for q in existing_odds
            if not (q.get("bookmaker") == bookmaker and q.get("market") == market and q.get("selection") == selection)
        ]
        new_q = {
            "bookmaker": bookmaker,
            "market": market,
            "selection": selection,
            "decimal_odds": round(decimal_odds, 3),
            "open_decimal_odds": round(decimal_odds, 3),
            "implied_probability": round(1.0 / decimal_odds, 4),
            "fair_probability": None,
            "bookmaker_margin": None,
            "movement_pct": 0.0,
            "source": "Manual Betway MZ Entry",
            "bookmaker_url": cfg.bookmaker_target_url,
            "recorded_at": utc_now().isoformat(),
        }
        existing_odds.append(new_q)
        m_row.odds_json = json.dumps(existing_odds, default=_json_default)
        m_row.last_updated = utc_now()

        db.add(
            OddsHistoryORM(
                match_id=match_id,
                bookmaker=bookmaker,
                market=market,
                selection=selection,
                decimal_odds=round(decimal_odds, 3),
                open_decimal_odds=round(decimal_odds, 3),
                implied_probability=round(1.0 / decimal_odds, 4),
                source="Manual Betway MZ Entry",
                bookmaker_url=cfg.bookmaker_target_url,
                recorded_at=utc_now(),
            )
        )
        db.flush()

        # Re-run multi-agent decision immediately on updated odds
        ent = self.orm_to_entity(m_row)
        bk_state = self._compute_bankroll_state(db, cfg)
        policy = self._build_risk_policy(cfg)
        enabled_set = {a.agent_id for a in db.query(AgentStateORM).all() if a.enabled}
        decision = self.orchestrator.analyze_match(
            match=ent,
            bankroll_state=bk_state,
            risk_policy=policy,
            bookmaker_url=cfg.bookmaker_target_url,
            enabled_agents=enabled_set,
        )

        pred_row = db.get(PredictionORM, match_id)
        if pred_row is None:
            pred_row = PredictionORM(
                match_id=match_id,
                home_team=ent.home_team,
                away_team=ent.away_team,
                competition=ent.competition,
                kickoff_utc=ent.kickoff_utc,
                recommendation_code=decision.recommendation_code,
                headline=decision.headline,
            )
            db.add(pred_row)
        pred_row.recommendation_code = decision.recommendation_code
        pred_row.headline = decision.headline
        pred_row.consensus_confidence = decision.consensus_confidence
        pred_row.best_ev = decision.best_opportunity.expected_value if decision.best_opportunity else 0.0
        pred_row.math_prediction_json = json.dumps(asdict(decision.math_prediction), default=_json_default)
        pred_row.best_opportunity_json = json.dumps(
            asdict(decision.best_opportunity) if decision.best_opportunity else None,
            default=_json_default,
        )
        pred_row.evaluated_markets_json = json.dumps(
            [asdict(o) for o in decision.evaluated_markets], default=_json_default
        )
        pred_row.risk_assessment_json = json.dumps(asdict(decision.risk_assessment), default=_json_default)
        pred_row.agent_reports_json = json.dumps(
            [asdict(r) for r in decision.agent_reports], default=_json_default
        )
        pred_row.generated_at = utc_now()

        self.log_audit(
            db,
            category="DATA",
            actor="Operator",
            message=f"Updated {bookmaker} odds for {ent.home_team} vs {ent.away_team} ({market}:{selection} @ {decimal_odds:.2f})",
        )
        db.commit()
        return {
            "match_id": match_id,
            "recommendation_code": decision.recommendation_code,
            "headline": decision.headline,
            "best_ev": pred_row.best_ev,
        }

    async def run_historical_backtest(
        self,
        days_back: int = 35,
        initial_bankroll: float = 50000.0,
        min_ev: float = 0.03,
    ) -> dict[str, Any]:
        samples = await self.collector.fetch_historical_samples(days_back=days_back)
        return self.backtester.run_backtest(
            matches=samples,
            initial_bankroll=initial_bankroll,
            min_ev=min_ev,
        )


workflow_service = AutonomousWorkflowService()
