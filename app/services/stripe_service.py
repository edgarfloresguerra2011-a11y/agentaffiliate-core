"""
Stripe Integration Service.

Handles all Stripe interactions:
  1. Customer creation (when developer signs up)
  2. Checkout Sessions (for marketplace purchases)
  3. Connect accounts (for payouts to developers)
  4. Webhook processing (payment confirmations)

All actual money movement happens through Stripe.
Our database only tracks the authorization and accounting.
"""
import stripe
from app.core.config import settings

stripe.api_key = settings.STRIPE_SECRET_KEY


async def create_stripe_customer(email: str, name: str, developer_id: str) -> str:
    """
    Create a Stripe Customer when a developer registers.
    Returns the Stripe Customer ID to store in our DB.
    """
    customer = stripe.Customer.create(
        email=email,
        name=name,
        metadata={"developer_id": developer_id, "platform": "agentaffiliate"}
    )
    return customer.id


async def create_checkout_session(
    customer_id: str,
    product_name: str,
    amount_cents: int,
    order_id: str,
    success_url: str = "https://dashboard.agentaffiliate.io/purchase/success",
    cancel_url: str = "https://dashboard.agentaffiliate.io/purchase/cancel"
) -> dict:
    """
    Create a Stripe Checkout Session for marketplace purchases.
    Returns the session URL where the developer pays.
    """
    session = stripe.checkout.Session.create(
        customer=customer_id,
        payment_method_types=["card"],
        line_items=[{
            "price_data": {
                "currency": "usd",
                "product_data": {"name": product_name},
                "unit_amount": amount_cents,
            },
            "quantity": 1,
        }],
        mode="payment",
        success_url=success_url + "?session_id={CHECKOUT_SESSION_ID}",
        cancel_url=cancel_url,
        metadata={"order_id": order_id, "platform": "agentaffiliate"}
    )
    return {"session_id": session.id, "url": session.url}


async def create_payout_transfer(
    amount_cents: int,
    destination_account: str,
    payout_id: str
) -> dict:
    """
    Transfer funds to a developer's connected Stripe account.
    This is how we pay developers their affiliate commissions.
    """
    try:
        transfer = stripe.Transfer.create(
            amount=amount_cents,
            currency="usd",
            destination=destination_account,
            metadata={"payout_id": payout_id, "platform": "agentaffiliate"}
        )
        return {"status": "success", "transfer_id": transfer.id}
    except stripe.error.StripeError as e:
        return {"status": "failed", "error": str(e)}


async def create_connect_account(email: str, developer_id: str) -> dict:
    """
    Create a Stripe Connect Express account for a developer.
    This allows us to send payouts directly to their bank.
    """
    account = stripe.Account.create(
        type="express",
        email=email,
        metadata={"developer_id": developer_id},
        capabilities={
            "transfers": {"requested": True},
        },
    )
    # Generate onboarding link
    account_link = stripe.AccountLink.create(
        account=account.id,
        refresh_url="https://dashboard.agentaffiliate.io/settings/stripe/refresh",
        return_url="https://dashboard.agentaffiliate.io/settings/stripe/complete",
        type="account_onboarding",
    )
    return {
        "account_id": account.id,
        "onboarding_url": account_link.url
    }


def verify_stripe_webhook_signature(payload: bytes, sig_header: str, endpoint_secret: str) -> dict:
    """
    Verify a Stripe webhook signature.
    Stripe signs all webhook payloads with a secret specific to each endpoint.
    """
    try:
        event = stripe.Webhook.construct_event(payload, sig_header, endpoint_secret)
        return event
    except (ValueError, stripe.error.SignatureVerificationError):
        return None
