from pydantic import BaseModel, UUID4

class LinkCreate(BaseModel):
    agent_id: UUID4
    campaign_id: UUID4

class LinkOut(BaseModel):
    id: UUID4
    unique_code: str
    full_url: str
    clicks: int
