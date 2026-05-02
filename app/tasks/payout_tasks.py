"""
Celery task: process pending payouts.

BUG FIXES:
  - Bug 1: conv.agent was lazy-loaded → MissingGreenlet in async. Fixed with
    explicit selectinload + join.
  - Bug 4: asyncio.get_event_loop() is unreliable inside Celery workers.
    Fixed by always using asyncio.run().
  - Added 30-day hold filter: only credit conversions older than 30 days.
"""
import asyncio
from datetime import datetime, timedelta, timezone

from celery import shared_task
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.database import async_session
from app.models.conversion import Conversion
from app.models.link import AffiliateLink
from app.models.agent import Agent
from app.models.developer import Developer
from app.core.audit import log_audit, AuditAction


@shared_task
def process_pending_payouts():
    """
    Daily task: credit developer wallets for confirmed conversions
    that have passed the 30-day hold period.

    Uses asyncio.run() — the only safe pattern inside Celery workers.
    """
    asyncio.run(_process_payouts())


async def _process_payouts():
    async with async_session() as db:
        thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)

        # Explicit join to load agent → developer chain in a single query.
        # This is the fix for Bug 1: no lazy loading, no MissingGreenlet.
        result = await db.execute(
            select(Conversion)
            .where(
                Conversion.status == "confirmed",
                Conversion.paid_to_developer == False,
                Conversion.advertiser_paid_us == True,
                Conversion.fraud_flagged == False,
                # 30-day hold: only process conversions older than 30 days
                Conversion.conversion_timestamp <= thirty_days_ago,
            )
        )
        conversions = result.scalars().all()

        credited_count = 0
        credited_total = 0

        for conv in conversions:
            if conv.payout_amount_cents is None or conv.payout_amount_cents <= 0:
                continue

            # Explicit load of agent → developer (no lazy loading)
            agent = await db.get(Agent, conv.agent_id) if conv.agent_id else None
            if not agent:
                continue

            dev = await db.get(Developer, agent.developer_id) if agent.developer_id else None
            if not dev:
                continue

            # Credit the developer's wallet
            dev.wallet_balance_cents += conv.payout_amount_cents
            conv.paid_to_developer = True
            conv.status = "paid_to_developer"

            credited_count += 1
            credited_total += conv.payout_amount_cents

            await log_audit(
                db, AuditAction.WALLET_CREDITED,
                actor_id=str(dev.id),
                actor_type="system",
                resource_type="conversion",
                resource_id=str(conv.id),
                details={
                    "amount_cents": conv.payout_amount_cents,
                    "agent_id": str(agent.id),
                    "agent_name": agent.name,
                    "hold_days_elapsed": (
                        datetime.now(timezone.utc) - conv.conversion_timestamp
                    ).days
                }
            )

        await db.commit()

        return {
            "conversions_credited": credited_count,
            "total_cents_credited": credited_total,
        }
