from celery import shared_task
from sqlalchemy import select
from app.core.database import async_session
from app.models.conversion import Conversion
from app.models.developer import Developer
from app.models.payout import Payout

@shared_task
def process_pending_payouts():
    # This would be triggered daily; check if 30 days have passed and advertiser has paid
    # Then credit developer's wallet balance
    # Placeholder: mark conversions as paid_to_developer if they are older than 30 days
    import asyncio
    
    async def _run():
        async with async_session() as db:
            # select conversions older than 30 days, not yet paid_to_developer
            # and advertiser_paid_us = True (in real scenario)
            # For demo, just credit based on time
            result = await db.execute(
                select(Conversion).filter(Conversion.status == "confirmed")
            )
            conversions = result.scalars().all()
            for conv in conversions:
                if not conv.paid_to_developer:
                    dev = await db.get(Developer, conv.agent.developer_id) if conv.agent else None
                    if dev:
                        dev.wallet_balance_cents += conv.payout_amount_cents
                        conv.paid_to_developer = True
                        conv.status = "paid_to_developer"
            await db.commit()
            
    loop = asyncio.get_event_loop()
    if loop.is_running():
        loop.create_task(_run())
    else:
        asyncio.run(_run())
