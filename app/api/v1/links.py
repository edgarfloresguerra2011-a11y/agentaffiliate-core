import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.schemas.link import LinkCreate, LinkOut
from app.models.link import AffiliateLink
from app.models.agent import Agent
from app.api.deps import get_current_developer, get_db
from sqlalchemy import select

router = APIRouter()

@router.post("/", response_model=LinkOut)
async def create_link(
    data: LinkCreate,
    dev = Depends(get_current_developer),
    db: AsyncSession = Depends(get_db)
):
    # verify agent belongs to dev
    agent = await db.get(Agent, data.agent_id)
    if not agent or agent.developer_id != dev.id:
        raise HTTPException(status_code=404, detail="Agent not found")
    code = str(uuid.uuid4())[:8]
    link = AffiliateLink(agent_id=data.agent_id, campaign_id=data.campaign_id,
                         unique_code=code)
    db.add(link)
    await db.commit()
    return LinkOut(id=link.id, unique_code=code,
                   full_url=f"https://agentaffiliate.io/r/{code}", clicks=0)

@router.get("/{code}/redirect")
async def redirect(code: str, db: AsyncSession = Depends(get_db)):
    # logging click and redirect to advertiser's landing page
    result = await db.execute(select(AffiliateLink).where(AffiliateLink.unique_code == code))
    link = result.scalar_one_or_none()
    if not link:
        raise HTTPException(status_code=404)
    link.clicks += 1
    # update agent total_clicks for antifraud
    agent = await db.get(Agent, link.agent_id)
    if agent:
        agent.total_clicks += 1
    await db.commit()
    # actual redirect URL would come from campaign; here placeholder
    return {"redirect_url": "https://advertiser.com/landing?ref=..."}  # real implementation will return RedirectResponse
