from pydantic import BaseModel, UUID4

class PayoutRequest(BaseModel):
    amount_cents: int
    method: str
    destination: str

class PayoutOut(BaseModel):
    id: UUID4
    status: str
    amount_cents: int
