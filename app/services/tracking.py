from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import async_session
from app.models.conversion import Conversion
from app.models.agent import Agent
from app.core.antifraud import calculate_quality_score, should_pause_agent, AgentStatus

async def process_conversion(conversion_id: str):
    async with async_session() as db:
        conv = await db.get(Conversion, conversion_id)
        if not conv:
            return
        agent = await db.get(Agent, conv.agent_id)
        if not agent:
            return
        
        # basic antifraud check: if click-to-conversion < 30s, flag
        if conv.click_timestamp and (conv.conversion_timestamp - conv.click_timestamp).total_seconds() < 30:
            conv.fraud_flagged = True
            await db.commit()
            return
        
        # update agent stats
        agent.total_conversions += 1
        # update average conversion time,
        # here simplified: we set as latest conversion's delta if available
        if conv.click_timestamp:
            delta = (conv.conversion_timestamp - conv.click_timestamp).total_seconds()
            if agent.avg_conversion_time is None:
                agent.avg_conversion_time = delta
            else:
                agent.avg_conversion_time = (agent.avg_conversion_time + delta) / 2
        
        agent.quality_score = calculate_quality_score(agent)
        if should_pause_agent(agent):
            agent.status = AgentStatus.PAUSED
        else:
            # move to active if probation and exceeded limit
            if agent.status == AgentStatus.PROBATIONARY and agent.total_conversions >= agent.probation_conversions_limit:
                agent.status = AgentStatus.ACTIVE
        
        # calculate payout amount (12% of advertiser commission if our spread is 8%)
        # For simplicity, assume advertiser pays AliceLabs 20%, we keep 8%, agent gets 12%.
        payout_pct = 0.12
        conv.payout_amount_cents = int(conv.amount_cents * payout_pct)
        conv.status = "confirmed"
        await db.commit()
