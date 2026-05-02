from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.schemas.agent import AgentCreate, AgentOut
from app.models.agent import Agent
from app.api.deps import get_current_developer, get_db
from sqlalchemy import select
from app.core.antifraud import AgentStatus

router = APIRouter()

@router.post("/", response_model=AgentOut)
async def create_agent(
    data: AgentCreate,
    dev = Depends(get_current_developer),
    db: AsyncSession = Depends(get_db)
):
    agent = Agent(
        developer_id=dev.id,
        name=data.name,
        agent_type=data.agent_type,
        base_model=data.base_model,
        status=AgentStatus.PROBATIONARY,
        probation_conversions_limit=50
    )
    db.add(agent)
    await db.commit()
    return AgentOut.from_orm(agent)

@router.get("/", response_model=list[AgentOut])
async def list_agents(dev = Depends(get_current_developer), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Agent).where(Agent.developer_id == dev.id))
    return [AgentOut.from_orm(a) for a in result.scalars().all()]
