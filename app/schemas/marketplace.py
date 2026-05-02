from pydantic import BaseModel, UUID4

class PurchaseRequest(BaseModel):
    product_id: UUID4
    agent_id: UUID4 | None = None
    pay_with_balance: bool = False

class PurchaseResponse(BaseModel):
    order_id: UUID4
    license_key: str
    status: str
