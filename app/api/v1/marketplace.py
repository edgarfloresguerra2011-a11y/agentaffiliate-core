"""
Marketplace with Agent Budget enforcement.
Agents can only spend within their developer-defined limits.
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.api.deps import get_current_developer, get_current_developer_via_api_key, require_scope, get_client_ip
from app.core.database import get_db
from app.core.audit import log_audit, AuditAction
from app.models.marketplace import MarketplaceProduct, MarketplaceOrder, MarketplaceLicense
from app.models.developer import Developer
from app.models.agent_budget import AgentBudget
from app.schemas.marketplace import PurchaseRequest, PurchaseResponse
import uuid

router = APIRouter()

@router.get("/products")
async def list_products(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(MarketplaceProduct).where(MarketplaceProduct.active == True))
    return result.scalars().all()

@router.post("/purchase", response_model=PurchaseResponse)
async def purchase(req: PurchaseRequest, request: Request,
                   dev: Developer = Depends(get_current_developer),
                   db: AsyncSession = Depends(get_db)):
    """Purchase by developer via dashboard (JWT auth)."""
    product = await db.get(MarketplaceProduct, req.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    dev_obj = await db.get(Developer, dev.id)
    total = product.price_cents
    if req.pay_with_balance:
        if dev_obj.wallet_balance_cents < total:
            raise HTTPException(status_code=400, detail="Insufficient balance")
        dev_obj.wallet_balance_cents -= total
        payment_method = "internal_balance"
    else:
        payment_method = "stripe"
    order = MarketplaceOrder(developer_id=dev.id, product_id=product.id,
                             agent_id=req.agent_id, total_cents=total,
                             status="completed", payment_method=payment_method)
    db.add(order)
    await db.commit()
    lic = MarketplaceLicense(order_id=order.id, developer_id=dev.id,
                             product_id=product.id, agent_id=req.agent_id,
                             license_key=str(uuid.uuid4()))
    db.add(lic)
    await log_audit(db, AuditAction.PURCHASE_COMPLETED, actor_id=str(dev.id),
                    resource_type="order", resource_id=str(order.id),
                    ip_address=get_client_ip(request),
                    details={"product": product.name, "total": total, "method": payment_method})
    await db.commit()
    return PurchaseResponse(order_id=order.id, license_key=lic.license_key, status="completed")

@router.post("/agent-purchase", response_model=PurchaseResponse)
async def agent_purchase(req: PurchaseRequest, request: Request,
                         db: AsyncSession = Depends(get_db),
                         auth: tuple = Depends(require_scope("purchase"))):
    """
    Autonomous purchase by an agent via API Key.
    Enforces budget limits set by the developer.
    """
    dev, api_key = auth
    client_ip = get_client_ip(request)
    product = await db.get(MarketplaceProduct, req.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    total = product.price_cents
    # Enforce agent budget
    if api_key.agent_id:
        budget_r = await db.execute(
            select(AgentBudget).where(AgentBudget.agent_id == api_key.agent_id))
        budget = budget_r.scalar_one_or_none()
        if budget:
            if total > budget.max_per_transaction_cents:
                raise HTTPException(status_code=403,
                    detail=f"Exceeds per-transaction limit ({budget.max_per_transaction_cents} cents)")
            if budget.spent_today_cents + total > budget.max_daily_cents:
                raise HTTPException(status_code=403, detail="Daily budget exceeded")
            if budget.spent_this_month_cents + total > budget.max_monthly_cents:
                raise HTTPException(status_code=403, detail="Monthly budget exceeded")
            budget.spent_today_cents += total
            budget.spent_this_month_cents += total
    dev_obj = await db.get(Developer, dev.id)
    if dev_obj.wallet_balance_cents < total:
        raise HTTPException(status_code=400, detail="Insufficient developer balance")
    dev_obj.wallet_balance_cents -= total
    order = MarketplaceOrder(developer_id=dev.id, product_id=product.id,
                             agent_id=api_key.agent_id, total_cents=total,
                             status="completed", payment_method="internal_balance")
    db.add(order)
    await db.commit()
    lic = MarketplaceLicense(order_id=order.id, developer_id=dev.id,
                             product_id=product.id, agent_id=api_key.agent_id,
                             license_key=str(uuid.uuid4()))
    db.add(lic)
    await log_audit(db, AuditAction.PURCHASE_BY_AGENT, actor_id=str(api_key.agent_id),
                    actor_type="agent", resource_type="order", resource_id=str(order.id),
                    ip_address=client_ip,
                    details={"product": product.name, "total": total, "api_key_name": api_key.name})
    await db.commit()
    return PurchaseResponse(order_id=order.id, license_key=lic.license_key, status="completed")
