import uuid
from sqlalchemy import Column, String, Float, Integer, DateTime, ForeignKey, Enum as SAEnum, func
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base
from app.core.antifraud import AgentStatus

class Agent(Base):
    __tablename__ = "agents"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    developer_id = Column(UUID(as_uuid=True), ForeignKey("developers.id"))
    name = Column(String, index=True)
    agent_type = Column(String)  # email_outreach, chatbot, etc.
    base_model = Column(String)
    status = Column(SAEnum(AgentStatus), default=AgentStatus.PROBATIONARY)
    probation_conversions_limit = Column(Integer, default=50)
    total_clicks = Column(Integer, default=0)
    total_conversions = Column(Integer, default=0)
    avg_conversion_time = Column(Float, nullable=True)  # in seconds
    quality_score = Column(Float, default=1.0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
