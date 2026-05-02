from fastapi import APIRouter
from app.api.v1 import auth, agents, campaigns, links, conversions, payouts, marketplace, api_keys, budgets, stripe_webhooks, offers, audit

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(agents.router, prefix="/agents", tags=["agents"])
api_router.include_router(campaigns.router, prefix="/campaigns", tags=["campaigns"])
api_router.include_router(links.router, prefix="/links", tags=["links"])
api_router.include_router(conversions.router, prefix="/conversions", tags=["conversions"])
api_router.include_router(payouts.router, prefix="/payouts", tags=["payouts"])
api_router.include_router(marketplace.router, prefix="/marketplace", tags=["marketplace"])
api_router.include_router(api_keys.router, prefix="/api-keys", tags=["api-keys"])
api_router.include_router(budgets.router, prefix="/budgets", tags=["budgets"])
api_router.include_router(stripe_webhooks.router, prefix="/webhooks", tags=["webhooks"])
api_router.include_router(offers.router, prefix="/offers", tags=["offers"])
api_router.include_router(audit.router, prefix="/audit", tags=["audit"])
