from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional, Dict, Any
from datetime import datetime

class EnrichmentData(BaseModel):
    contact_name: Optional[str] = None
    job_title: Optional[str] = None
    seniority_level: Optional[str] = None
    email_verified: bool = False
    annual_revenue_estimate: Optional[str] = None
    funding_stage: Optional[str] = None
    tech_stack: Optional[str] = None # JSON string
    hiring_signals: Optional[str] = None # JSON string
    enrichment_source: Optional[str] = None
    enrichment_confidence: float = 0.0
    enriched_at: Optional[datetime] = None

class ScoreBreakdown(BaseModel):
    intent_score: float
    business_score: float
    ml_score: float
    source_score: float
    firmographic: float
    demographic: float

class ApolloLead(BaseModel):
    id: Optional[int] = None
    user_id: int
    name: str = ""
    email: Optional[str] = None
    source: str = ""
    industry: Optional[str] = None
    company_size: Optional[str] = "unknown"
    
    # Raw & Intent
    raw_text: str = ""
    intent_score: int = 0
    intent_level: str = "low"
    detected_signals: Optional[str] = None # JSON string
    
    # Enrichment
    enrichment: Optional[EnrichmentData] = None
    
    # Scoring
    final_score: int = 0
    rating: str = "Not a fit"
    priority: str = "❌ SKIP"
    score_explanation: str = ""
    score_breakdown: Optional[ScoreBreakdown] = None
    
    # Outreach
    outreach_status: str = "pending"
    sequence_status: str = "not_enrolled"
    sequence_type: Optional[str] = None
    
    # Meta
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

class BehavioralEvent(BaseModel):
    lead_id: int
    event_type: str # 'email_open' | 'link_click' | 'reply_received'
    url: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.now)
