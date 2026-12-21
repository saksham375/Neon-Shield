from pydantic import BaseModel, Field
from enum import Enum
from datetime import datetime
from typing import Optional, Dict, Any, List
import uuid


class AttackType(str, Enum):
    UDP_FLOOD = "udp_flood"
    SYN_FLOOD = "syn_flood"
    HTTP_FLOOD = "http_flood"
    UNKNOWN = "unknown"


class GeoLocation(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lng: float = Field(..., ge=-180, le=180)
    country: str
    city: Optional[str] = None
    region: Optional[str] = None
    isp: Optional[str] = None
    asn: Optional[str] = None


class FeatureContribution(BaseModel):
    """A single feature's contribution to the classification"""
    name: str
    display_name: str
    value: float
    unit: Optional[str] = None
    contribution: float  # Positive = increases classification, negative = decreases
    impact: str  # "HIGH", "MEDIUM", "LOW"
    direction: str  # "increases" or "decreases"
    description: Optional[str] = None


class AttackEvent(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    source: GeoLocation
    target: GeoLocation
    source_ip: Optional[str] = None
    target_ip: Optional[str] = None
    attack_type: AttackType
    confidence: float = Field(..., ge=0.0, le=1.0)
    volume_rps: int = Field(..., gt=0)  # Requests per second
    packet_size: Optional[int] = None
    protocol: Optional[str] = None
    
    # Explainability fields (NEW)
    probabilities: Optional[Dict[str, float]] = None  # {udp_flood: 0.85, syn_flood: 0.10, ...}
    feature_contributions: Optional[Dict[str, float]] = None  # {packet_rate: +0.42, ...}
    top_features: Optional[List[FeatureContribution]] = None  # Top contributing features
    explanation_text: Optional[str] = None  # Human-readable explanation
    threshold_used: Optional[float] = None  # The adaptive threshold that was applied
    
    metadata: Optional[Dict[str, Any]] = None

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class AttackStats(BaseModel):
    total_attacks: int = 0
    active_threats: int = 0
    countries_affected: int = 0
    udp_floods: int = 0
    syn_floods: int = 0
    http_floods: int = 0
    top_source_country: Optional[str] = None
    top_target_country: Optional[str] = None
    avg_confidence: float = 0.0
    peak_rps: int = 0


class AttackFilter(BaseModel):
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    attack_type: Optional[AttackType] = None
    min_confidence: Optional[float] = None
    max_confidence: Optional[float] = None
    source_country: Optional[str] = None
    target_country: Optional[str] = None


class WebSocketMessage(BaseModel):
    event: str
    data: Dict[str, Any]
    timestamp: datetime = Field(default_factory=datetime.utcnow)
