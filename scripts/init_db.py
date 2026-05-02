import asyncio
from app.core.database import async_session, engine, Base
from app.models import (
    developer, agent, campaign, link, conversion, payout, 
    marketplace, api_key, audit_log, agent_budget, offer, click
)
from app.core.security import hash_password
from app.models.developer import Developer
from app.models.campaign import Campaign
from app.models.offer import Offer
from app.models.marketplace import MarketplaceProduct

async def init():
    async with engine.begin() as conn:
        # Warning: create_all doesn't handle migrations. For production use Alembic.
        await conn.run_sync(Base.metadata.create_all)
        
    async with async_session() as db:
        # Create test developer
        dev = Developer(
            email="test@alicelabs.site", 
            hashed_password=hash_password("1234"),
            legal_name="Test Dev", 
            is_company=True,
            wallet_balance_cents=100000  # Start with $1000 for testing
        )
        db.add(dev)
        await db.flush() # Get IDs

        # Add campaigns
        c1 = Campaign(advertiser_name="Shopify", product_name="Shopify Partners",
                         commission_percent=20, landing_url="https://shopify.com/partners")
        c2 = Campaign(advertiser_name="Bitdefender", product_name="Bitdefender Security",
                         commission_percent=30, landing_url="https://bitdefender.com/affiliates")
        db.add(c1)
        db.add(c2)
        await db.flush()

        # Add Offers (The real commission rates)
        db.add(Offer(
            campaign_id=c1.id,
            name="Shopify Standard",
            advertiser_commission_pct=0.20,
            platform_fee_pct=0.08,
            developer_payout_pct=0.12,
            landing_url="https://shopify.com/partners",
            hold_days=30
        ))
        db.add(Offer(
            campaign_id=c2.id,
            name="Bitdefender Premium",
            advertiser_commission_pct=0.30,
            platform_fee_pct=0.10,
            developer_payout_pct=0.20,
            landing_url="https://bitdefender.com/affiliates",
            hold_days=30
        ))

        # Add marketplace products
        db.add(MarketplaceProduct(
            name="Shopify Outreach Skill",
            product_type="skill",
            price_cents=2900,
            description="Email sequence skill for Shopify promotion"
        ))
        db.add(MarketplaceProduct(
            name="Bitdefender Security Bot",
            product_type="skill",
            price_cents=4900,
            description="Autonomous support bot for Bitdefender"
        ))

        await db.commit()
        print("Database initialized with seed data.")

if __name__ == "__main__":
    asyncio.run(init())
