from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from app.api.deps import get_current_developer, get_db
from app.models.audit_log import AuditLog
from app.models.agent import Agent
from app.models.conversion import Conversion
from pydantic import BaseModel, UUID4, AwareDatetime
from typing import List

router = APIRouter()

class AuditLogOut(BaseModel):
    id: UUID4 | None
    action: str
    actor_id: str | None
    actor_type: str
    resource_type: str | None
    resource_id: str | None
    severity: str
    details: dict
    timestamp: AwareDatetime

    class Config:
        from_attributes = True

@router.get("/", response_model=List[AuditLogOut])
async def list_audit_logs(
    db: AsyncSession = Depends(get_db),
    dev = Depends(get_current_developer)
):
    """
    List audit logs for the developer.
    Includes logs where the developer is the actor OR logs related to their agents/conversions.
    """
    # 1. Get developer's Agent IDs
    agents_r = await db.execute(select(Agent.id).where(Agent.developer_id == dev.id))
    agent_ids = [str(aid) for aid in agents_r.scalars().all()]
    
    # 2. Get Conversion IDs for those agents
    conv_ids = []
    if agent_ids:
        convs_r = await db.execute(select(Conversion.id).where(Conversion.agent_id.in_(agent_ids)))
        conv_ids = [str(cid) for cid in convs_r.scalars().all()]

    # 3. Query logs: actor_id IS dev OR resource_id IN agent_ids/conv_ids
    query = select(AuditLog).where(
        or_(
            AuditLog.actor_id == str(dev.id),
            AuditLog.resource_id.in_(agent_ids + conv_ids)
        )
    ).order_by(AuditLog.timestamp.desc()).limit(50)
    
    result = await db.execute(query)
    return result.scalars().all()
