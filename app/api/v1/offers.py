from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.api.deps import get_current_developer, get_db
from app.models.offer import Offer
from app.models.campaign import Campaign
from pydantic import BaseModel, UUID4
from typing import List

router = APIRouter()

class OfferOut(BaseModel):
    id: UUID4
    campaign_id: UUID4
    name: str
    description: str | None
    advertiser_commission_pct: float
    developer_payout_pct: float
    landing_url: str
    hold_days: int

    class Config:
        from_attributes = True

@router.get("/", response_model=List[OfferOut])
async def list_offers(db: AsyncSession = Depends(get_db)):
    """List all active affiliate offers/programs."""
    result = await db.execute(select(Offer).where(Offer.active == True))
    return result.scalars().all()

@router.get("/{offer_id}", response_model=OfferOut)
async def get_offer(offer_id: UUID4, db: AsyncSession = Depends(get_db)):
    offer = await db.get(Offer, offer_id)
    if not offer:
        raise HTTPException(status_code=404, detail="Offer not found")
    return offer
