"""
Agent budget management endpoints.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, UUID4
from app.api.deps import get_current_developer, get_db
from app.core.audit import log_audit, AuditAction
from app.models.agent_budget import AgentBudget
from app.models.agent import Agent
from app.models.developer import Developer

router = APIRouter()

class SetBudgetRequest(BaseModel):
    agent_id: UUID4
    max_per_transaction_cents: int = 5000
    max_daily_cents: int = 10000
    max_monthly_cents: int = 50000
    require_approval_above_cents: int = 10000

class BudgetOut(BaseModel):
    agent_id: UUID4
    max_per_transaction_cents: int
    max_daily_cents: int
    max_monthly_cents: int
    spent_today_cents: int
    spent_this_month_cents: int

@router.post("/", response_model=BudgetOut)
async def set_agent_budget(data: SetBudgetRequest,
                           dev: Developer = Depends(get_current_developer),
                           db: AsyncSession = Depends(get_db)):
    agent = await db.get(Agent, data.agent_id)
    if not agent or agent.developer_id != dev.id:
        raise HTTPException(status_code=404, detail="Agent not found")
    result = await db.execute(select(AgentBudget).where(AgentBudget.agent_id == data.agent_id))
    budget = result.scalar_one_or_none()
    if budget:
        budget.max_per_transaction_cents = data.max_per_transaction_cents
        budget.max_daily_cents = data.max_daily_cents
        budget.max_monthly_cents = data.max_monthly_cents
        budget.require_approval_above_cents = data.require_approval_above_cents
    else:
        budget = AgentBudget(agent_id=data.agent_id, developer_id=dev.id,
                             max_per_transaction_cents=data.max_per_transaction_cents,
                             max_daily_cents=data.max_daily_cents,
                             max_monthly_cents=data.max_monthly_cents,
                             require_approval_above_cents=data.require_approval_above_cents)
        db.add(budget)
    await log_audit(db, AuditAction.AGENT_BUDGET_SET, actor_id=str(dev.id),
                    resource_type="agent_budget", resource_id=str(data.agent_id),
                    details={"daily": data.max_daily_cents, "monthly": data.max_monthly_cents})
    await db.commit()
    return BudgetOut(agent_id=data.agent_id,
                     max_per_transaction_cents=budget.max_per_transaction_cents,
                     max_daily_cents=budget.max_daily_cents,
                     max_monthly_cents=budget.max_monthly_cents,
                     spent_today_cents=budget.spent_today_cents,
                     spent_this_month_cents=budget.spent_this_month_cents)

@router.get("/{agent_id}", response_model=BudgetOut)
async def get_agent_budget(agent_id: str,
                           dev: Developer = Depends(get_current_developer),
                           db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AgentBudget).where(AgentBudget.agent_id == agent_id))
    budget = result.scalar_one_or_none()
    if not budget or budget.developer_id != dev.id:
        raise HTTPException(status_code=404, detail="Budget not found")
    return BudgetOut(agent_id=budget.agent_id,
                     max_per_transaction_cents=budget.max_per_transaction_cents,
                     max_daily_cents=budget.max_daily_cents,
                     max_monthly_cents=budget.max_monthly_cents,
                     spent_today_cents=budget.spent_today_cents,
                     spent_this_month_cents=budget.spent_this_month_cents)
