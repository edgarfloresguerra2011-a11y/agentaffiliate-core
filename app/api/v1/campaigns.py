from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.campaign import Campaign
from app.core.database import get_db
from sqlalchemy import select

router = APIRouter()

@router.get("/")
async def list_campaigns(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Campaign).where(Campaign.active == True))
    return result.scalars().all()
