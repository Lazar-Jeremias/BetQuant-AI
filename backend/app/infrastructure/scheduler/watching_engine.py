"""
Real-Time Watching & Server Background Scheduler Engine.

Runs persistent scheduled background jobs locally on Windows or on a cloud server:
1. Scheduled Autonomous Multi-Agent Intelligence & Execution Cycle.
2. 60-Second Match Countdown & Live Status Watcher emitting exact transition alerts:
   - MATCH STARTING IN 30 MINUTES
   - MATCH STARTING IN 15 MINUTES
   - MATCH STARTING IN 5 MINUTES
   - MATCH LIVE
   - MATCH FINISHED
Supports Admin Panel Pause, Resume, Stop, Interval Reconfiguration & Manual Trigger.
"""

from __future__ import annotations

import asyncio
from datetime import timezone
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.application.workflows.autonomous_workflow import workflow_service
from app.domain.entities.models import MatchStatus, utc_now
from app.infrastructure.persistence.database import SessionLocal
from app.infrastructure.persistence.orm_models import MatchORM, SystemConfigORM
from app.presentation.ws.connection_manager import event_bus


class RealTimeWatchingEngine:
    """Persistent APScheduler background monitoring daemon with admin controls."""

    def __init__(self) -> None:
        self.scheduler = AsyncIOScheduler(timezone="UTC")
        self.state: str = "STOPPED"  # RUNNING, PAUSED, STOPPED
        self._emitted_milestones: set[tuple[str, str]] = set()
        self._cycle_minutes: int = 10

    def start(self, run_initial_cycle: bool = True) -> None:
        with SessionLocal() as db:
            cfg = db.get(SystemConfigORM, 1)
            enabled = cfg.scheduler_enabled if cfg else True
            self._cycle_minutes = max(1, cfg.agent_cycle_minutes if cfg else 10)

        if not self.scheduler.running:
            self.scheduler.add_job(
                self._scheduled_agent_cycle,
                trigger=IntervalTrigger(minutes=self._cycle_minutes),
                id="autonomous_agent_cycle",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
            )
            self.scheduler.add_job(
                self._watch_match_countdowns,
                trigger=IntervalTrigger(seconds=60),
                id="live_match_watcher",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
            )
            self.scheduler.start()

        if enabled:
            self.state = "RUNNING"
            if run_initial_cycle:
                asyncio.create_task(workflow_service.execute_full_cycle(trigger_source="StartupAutoRun"))
        else:
            self.scheduler.pause()
            self.state = "PAUSED"

    def pause(self) -> dict[str, Any]:
        if self.scheduler.running and self.state == "RUNNING":
            self.scheduler.pause()
        self.state = "PAUSED"
        self._persist_enabled(False)
        return self.status_snapshot()

    def resume(self) -> dict[str, Any]:
        if not self.scheduler.running:
            self._persist_enabled(True)
            self.start(run_initial_cycle=False)
        else:
            self.scheduler.resume()
            self.state = "RUNNING"
            self._persist_enabled(True)
        return self.status_snapshot()

    def stop(self) -> dict[str, Any]:
        if self.scheduler.running:
            self.scheduler.remove_all_jobs()
            self.scheduler.pause()
        self.state = "STOPPED"
        self._persist_enabled(False)
        return self.status_snapshot()

    def update_intervals(self, cycle_minutes: int) -> dict[str, Any]:
        self._cycle_minutes = max(1, cycle_minutes)
        if self.scheduler.running:
            self.scheduler.add_job(
                self._scheduled_agent_cycle,
                trigger=IntervalTrigger(minutes=self._cycle_minutes),
                id="autonomous_agent_cycle",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
            )
        return self.status_snapshot()

    def status_snapshot(self) -> dict[str, Any]:
        jobs = []
        if self.scheduler.running:
            for job in self.scheduler.get_jobs():
                nxt = job.next_run_time.isoformat() if getattr(job, "next_run_time", None) else None
                jobs.append({"id": job.id, "next_run_time": nxt})
        return {
            "engine_state": self.state,
            "is_running_cycle": workflow_service.is_running_cycle,
            "agent_cycle_minutes": self._cycle_minutes,
            "last_cycle_at": workflow_service.last_cycle_at,
            "last_cycle_summary": workflow_service.last_cycle_summary,
            "jobs": jobs,
            "milestones_emitted_count": len(self._emitted_milestones),
        }

    @staticmethod
    def _persist_enabled(enabled: bool) -> None:
        with SessionLocal() as db:
            cfg = db.get(SystemConfigORM, 1)
            if cfg:
                cfg.scheduler_enabled = enabled
                db.commit()

    async def _scheduled_agent_cycle(self) -> None:
        if self.state != "RUNNING":
            return
        await workflow_service.execute_full_cycle(trigger_source="ScheduledServerDaemon")

    async def _watch_match_countdowns(self) -> None:
        if self.state != "RUNNING":
            return
        now = utc_now()
        alerts_to_send: list[tuple[str, dict[str, Any]]] = []

        with SessionLocal() as db:
            rows = (
                db.query(MatchORM)
                .filter(
                    MatchORM.status.in_(
                        [
                            MatchStatus.SCHEDULED.value,
                            MatchStatus.STARTING_SOON.value,
                            MatchStatus.LIVE.value,
                            MatchStatus.FINISHED.value,
                        ]
                    )
                )
                .all()
            )
            for row in rows:
                kickoff = row.kickoff_utc
                if kickoff.tzinfo is None:
                    kickoff = kickoff.replace(tzinfo=timezone.utc)
                mins = (kickoff - now).total_seconds() / 60.0
                label = f"{row.home_team} vs {row.away_team} ({row.competition})"

                if row.status == MatchStatus.LIVE.value:
                    key = (row.match_id, "MATCH LIVE")
                    if key not in self._emitted_milestones:
                        self._emitted_milestones.add(key)
                        alerts_to_send.append(("MATCH LIVE", {"match_id": row.match_id, "match": label}))
                elif row.status == MatchStatus.FINISHED.value:
                    key = (row.match_id, "MATCH FINISHED")
                    if key not in self._emitted_milestones and mins >= -180:
                        self._emitted_milestones.add(key)
                        alerts_to_send.append(("MATCH FINISHED", {"match_id": row.match_id, "match": label}))
                elif 0 < mins <= 32:
                    if row.status == MatchStatus.SCHEDULED.value:
                        row.status = MatchStatus.STARTING_SOON.value
                    milestone = (
                        "MATCH STARTING IN 5 MINUTES"
                        if mins <= 6
                        else (
                            "MATCH STARTING IN 15 MINUTES"
                            if mins <= 16
                            else "MATCH STARTING IN 30 MINUTES"
                        )
                    )
                    key = (row.match_id, milestone)
                    if key not in self._emitted_milestones:
                        self._emitted_milestones.add(key)
                        alerts_to_send.append(
                            (milestone, {"match_id": row.match_id, "match": label, "minutes_left": round(mins, 1)})
                        )
            db.commit()

        for title, payload in alerts_to_send:
            await event_bus.broadcast("MATCH_WATCHER", f"{title}: {payload['match']}", payload)


watching_engine = RealTimeWatchingEngine()
