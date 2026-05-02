from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.api.deps import get_current_developer, get_db
from app.models.audit_log import AuditLog
from typing import List
import pydantic

router = APIRouter()

class AuditLogOut(pydantic.BaseModel):
    id: str | None
    action: str
    actor_id: str | None
    actor_type: str
    resource_type: str | None
    resource_id: str | None
    severity: str
    details: dict
    timestamp: str

    class Config:
        from_attributes = True

@router.get("/")
async def list_audit_logs(
    db: AsyncSession = Depends(get_db),
    dev = Depends(get_current_developer)
):
    """List audit logs related to the current developer."""
    # We filter by actor_id (the developer) OR resource_id if it's one of their agents
    # For simplicity, we filter by actor_id = dev.id
    result = await db.execute(
        select(AuditLog)
        .where(AuditLog.actor_id == str(dev.id))
        .order_by(AuditLog.timestamp.desc())
        .limit(50)
    )
    return result.scalars().all()
