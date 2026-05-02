from datetime import datetime, timedelta
from enum import Enum

class AgentStatus(Enum):
    PROBATIONARY = "probationary"
    ACTIVE = "active"
    PAUSED = "paused"

def calculate_quality_score(agent):
    total_clicks = agent.total_clicks
    if total_clicks < 10:
        return 1.0  # trust until data
    conversion_rate = agent.total_conversions / total_clicks
    # speed factor: penalize if average click-to-conversion < 30s
    avg_time = agent.avg_conversion_time
    if avg_time and avg_time < 30:
        conversion_rate *= 0.5
    return min(1.0, conversion_rate * 25)  # 4% CVR = 1.0 score

def should_pause_agent(agent) -> bool:
    score = calculate_quality_score(agent)
    return score < 0.1  # threshold: less than 0.4% CVR triggers pause
