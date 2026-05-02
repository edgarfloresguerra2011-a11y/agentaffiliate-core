import asyncio
from app.core.database import async_session, engine, Base
from app.models import developer, agent, campaign, link, conversion, payout, marketplace
from app.core.security import hash_password
from app.models.developer import Developer
from app.models.campaign import Campaign
from app.models.marketplace import MarketplaceProduct

async def init():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_session() as db:
        # create test developer
        dev = Developer(email="test@alicelabs.site", hashed_password=hash_password("1234"),
                         legal_name="Test Dev", is_company=True)
        db.add(dev)
        # add campaigns
        db.add(Campaign(advertiser_name="Shopify", product_name="Shopify Partners",
                         commission_percent=20))
        db.add(Campaign(advertiser_name="Bitdefender", product_name="Bitdefender Security",
                         commission_percent=30))
        # add marketplace product
        db.add(MarketplaceProduct(name="Shopify Outreach Skill",
                                  product_type="skill",
                                  price_cents=2900,
                                  description="Email sequence skill for Shopify promotion"))
        await db.commit()

if __name__ == "__main__":
    asyncio.run(init())
