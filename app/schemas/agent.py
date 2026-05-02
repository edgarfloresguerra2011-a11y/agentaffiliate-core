from pydantic import BaseModel, UUID4
from datetime import datetime

class AgentCreate(BaseModel):
    name: str
    agent_type: str
    base_model: str

class AgentOut(BaseModel):
    id: UUID4
    name: str
    agent_type: str
    status: str
    quality_score: float
    total_conversions: int
    class Config:
        from_attributes = True
