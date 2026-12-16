"""Agent Control Centre Router — Live telemetry, toggle activation & manual cycle execution."""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.application.workflows.autonomous_workflow import workflow_service
from app.domain.entities.models import AgentStatus
from app.infrastructure.persistence.database import get_db
from app.infrastructure.persistence.orm_models import AgentStateORM


router = APIRouter(prefix="/api/agents", tags=["Agent Control Centre"])


class AgentToggleInput(BaseModel):
    enabled: bool


@router.get("")
def list_agents(db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.query(AgentStateORM).all()
    return {
        "is_running_cycle": workflow_service.is_running_cycle,
        "last_cycle_at": workflow_service.last_cycle_at,
        "last_cycle_summary": workflow_service.last_cycle_summary,
        "agents": [
            {
                "agent_id": r.agent_id,
                "agent_name": r.agent_name,
                "role": r.role,
                "enabled": r.enabled,
                "status": r.status if r.enabled else AgentStatus.DISABLED.value,
                "current_task": r.current_task,
                "last_execution": r.last_execution.isoformat() if r.last_execution else None,
                "last_duration_ms": r.last_duration_ms,
                "analyses_count": r.analyses_count,
                "errors_count": r.errors_count,
                "last_result_summary": r.last_result_summary,
            }
            for r in rows
        ],
    }


@router.patch("/{agent_id}")
def toggle_agent(
    agent_id: str,
    payload: AgentToggleInput,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    row = db.get(AgentStateORM, agent_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found.")

    if agent_id in ("mathematical_analysis", "risk_management") and not payload.enabled:
        raise HTTPException(
            status_code=400,
            detail="Core safety/quantitative agents (Mathematical & Risk Management) cannot be disabled.",
        )

    row.enabled = payload.enabled
    row.status = AgentStatus.IDLE.value if payload.enabled else AgentStatus.DISABLED.value
    workflow_service.log_audit(
        db,
        category="AGENT",
        actor="Operator",
        message=f"{'Enabled' if payload.enabled else 'Disabled'} {row.agent_name}",
    )
    db.commit()
    return {"agent_id": row.agent_id, "enabled": row.enabled, "status": row.status}


@router.post("/run-cycle")
async def trigger_autonomous_cycle() -> dict[str, Any]:
    return await workflow_service.execute_full_cycle(trigger_source="ManualOperatorTrigger")
