"""
Affiliate Links — with REAL redirect and click tracking.

BUG FIX:
  - Bug 2: redirect endpoint was returning JSON placeholder instead of
    actually redirecting the user. Now returns RedirectResponse to the
    campaign's landing URL (from the Offer model).
  - Added: Click model recording with our own timestamp for antifraud.
"""
import uuid
import hashlib
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.schemas.link import LinkCreate, LinkOut
from app.models.link import AffiliateLink
from app.models.agent import Agent
from app.models.campaign import Campaign
from app.models.offer import Offer
from app.models.click import Click
from app.api.deps import get_current_developer, get_db
from app.core.audit import log_audit, AuditAction

router = APIRouter()


@router.post("/", response_model=LinkOut)
async def create_link(
    data: LinkCreate,
    dev=Depends(get_current_developer),
    db: AsyncSession = Depends(get_db)
):
    # Verify agent belongs to dev
    agent = await db.get(Agent, data.agent_id)
    if not agent or agent.developer_id != dev.id:
        raise HTTPException(status_code=404, detail="Agent not found")

    # Verify campaign exists
    campaign = await db.get(Campaign, data.campaign_id)
    if not campaign or not campaign.active:
        raise HTTPException(status_code=404, detail="Campaign not found or inactive")

    code = str(uuid.uuid4())[:8]
    link = AffiliateLink(
        agent_id=data.agent_id,
        campaign_id=data.campaign_id,
        unique_code=code
    )
    db.add(link)
    await db.commit()

    return LinkOut(
        id=link.id,
        unique_code=code,
        full_url=f"https://agentaffiliate.io/r/{code}",
        clicks=0
    )


@router.get("/{code}/redirect")
async def redirect(code: str, request: Request, db: AsyncSession = Depends(get_db)):
    """
    Real redirect endpoint. Logs the click with OUR timestamp,
    then 302-redirects the user to the advertiser's landing page.
    """
    # Find the link
    result = await db.execute(
        select(AffiliateLink).where(AffiliateLink.unique_code == code)
    )
    link = result.scalar_one_or_none()
    if not link:
        raise HTTPException(status_code=404, detail="Link not found")

    # Increment click counter on link
    link.clicks += 1

    # Update agent total_clicks for antifraud
    agent = await db.get(Agent, link.agent_id)
    if agent:
        agent.total_clicks += 1

    # Record the click with OUR timestamp (not the advertiser's)
    client_ip = request.headers.get("X-Forwarded-For",
                                     request.client.host if request.client else "unknown")
    ua = request.headers.get("User-Agent", "")
    referer = request.headers.get("Referer", "")

    # Fingerprint for deduplication: hash(ip + user_agent + link_id)
    fingerprint = hashlib.sha256(
        f"{client_ip}:{ua}:{link.id}".encode()
    ).hexdigest()[:32]

    click = Click(
        link_id=link.id,
        agent_id=link.agent_id,
        ip_address=client_ip,
        user_agent=ua[:500] if ua else None,  # truncate to prevent abuse
        referer=referer[:500] if referer else None,
        fingerprint=fingerprint
    )
    db.add(click)
    await db.commit()

    # Get the actual landing URL from the Offer tied to this campaign
    offer_result = await db.execute(
        select(Offer).where(
            Offer.campaign_id == link.campaign_id,
            Offer.active == True
        ).limit(1)
    )
    offer = offer_result.scalar_one_or_none()

    if offer and offer.landing_url:
        # Real redirect with the affiliate code as ref parameter
        redirect_url = f"{offer.landing_url}?ref={code}"
    else:
        # Fallback: try campaign-level URL, or fail gracefully
        campaign = await db.get(Campaign, link.campaign_id)
        if campaign:
            # Use a generic fallback — but this should never happen in production
            redirect_url = f"https://agentaffiliate.io/offer-unavailable?campaign={campaign.advertiser_name}"
        else:
            redirect_url = "https://agentaffiliate.io/offer-unavailable"

    return RedirectResponse(url=redirect_url, status_code=302)
