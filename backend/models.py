"""
Pydantic Models/Schemas - Phase 3
Purpose: Request/response validation models for API endpoints.

Schemas:
- User: Admin user management
- Violation: Traffic violation records
- Frame: Video frame from edge device
- Auth: JWT token responses
"""

from pydantic import BaseModel, Field, EmailStr, validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


# ============================================================================
# AUTH & USER SCHEMAS
# ============================================================================

class UserRole(str, Enum):
    """User roles."""
    ADMIN = "admin"
    OPERATOR = "operator"
    VIEWER = "viewer"


class UserBase(BaseModel):
    """Base user model."""
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    full_name: Optional[str] = Field(None, max_length=100)
    role: UserRole = UserRole.OPERATOR


class UserCreate(UserBase):
    """User creation request."""
    password: str = Field(..., min_length=8, max_length=100)
    
    @validator('password')
    def validate_password(cls, v):
        """Ensure password has complexity."""
        has_upper = any(c.isupper() for c in v)
        has_lower = any(c.islower() for c in v)
        has_digit = any(c.isdigit() for c in v)
        
        if not (has_upper and has_lower and has_digit):
            raise ValueError('Password must contain uppercase, lowercase, and digits')
        
        return v


class UserUpdate(BaseModel):
    """User update request."""
    email: Optional[EmailStr] = None
    full_name: Optional[str] = None
    role: Optional[UserRole] = None
    password: Optional[str] = None


class UserResponse(UserBase):
    """User response."""
    id: int
    is_active: bool
    created_at: datetime
    last_login: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    """JWT token response."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds
    refresh_token: Optional[str] = None


class LoginRequest(BaseModel):
    """Login credentials."""
    username: str
    password: str


# ============================================================================
# FRAME & DETECTION SCHEMAS
# ============================================================================

class FrameData(BaseModel):
    """Frame data from edge device."""
    timestamp: datetime
    frame_count: int
    frame_data: str  # base64 encoded JPEG
    frame_width: int
    frame_height: int
    jpeg_quality: int


class DetectionBox(BaseModel):
    """Single detection bounding box."""
    bbox: List[int]  # [x1, y1, x2, y2]
    confidence: float
    class_id: int
    class_name: str
    width: int
    height: int
    center: List[int]  # [x, y]


class DetectionResult(BaseModel):
    """Detection result from ML pipeline."""
    frame_id: int
    total_detections: int
    vehicles: List[DetectionBox]
    persons: List[DetectionBox]
    inference_time_ms: float


# ============================================================================
# VIOLATION SCHEMAS
# ============================================================================

class ViolationType(str, Enum):
    """Violation types."""
    OVERSPEEDING = "overspeeding"
    HELMET = "helmet"
    SIGNAL_JUMP = "signal_jump"
    PARKING = "parking"
    LANE_CROSSING = "lane_crossing"
    OTHER = "other"


class ViolationSeverity(str, Enum):
    """Violation severity levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ViolationCreate(BaseModel):
    """Create violation record."""
    violation_id: str
    violation_type: ViolationType
    severity: ViolationSeverity
    track_id: int
    vehicle_class: str
    detected_at: datetime
    metadata: Optional[Dict[str, Any]] = None
    evidence_video_url: Optional[str] = None
    evidence_frames_count: int = 0
    s3_bucket: Optional[str] = None
    s3_key: Optional[str] = None
    ml_confidence: Optional[float] = None
    location_name: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class ViolationUpdate(BaseModel):
    """Update violation record."""
    is_processed: Optional[bool] = None
    is_reviewed: Optional[bool] = None
    fine_issued: Optional[bool] = None
    fine_amount: Optional[float] = None
    fine_paid: Optional[bool] = None
    notes: Optional[str] = None
    thumbnail_url: Optional[str] = None


class ViolationResponse(ViolationCreate):
    """Violation response."""
    id: int
    is_processed: bool
    is_reviewed: bool
    is_uploaded: bool
    fine_issued: bool
    fine_paid: bool
    ml_confidence: Optional[float]
    created_at: datetime
    updated_at: datetime
    reviewed_at: Optional[datetime] = None
    thumbnail_url: Optional[str] = None
    
    class Config:
        from_attributes = True


class ViolationListResponse(BaseModel):
    """Violation list with pagination."""
    total: int
    page: int
    page_size: int
    violations: List[ViolationResponse]


# ============================================================================
# ANALYTICS SCHEMAS
# ============================================================================

class DailyStatistic(BaseModel):
    """Daily statistics."""
    date: str  # YYYY-MM-DD
    total_violations: int
    overspeeding: int
    helmet: int
    signal_jump: int
    high_severity: int
    medium_severity: int
    low_severity: int


class ViolationTypeCount(BaseModel):
    """Violation type counts."""
    type: ViolationType
    count: int
    percentage: float


class AnalyticsResponse(BaseModel):
    """Dashboard analytics."""
    total_violations: int
    violations_today: int
    violations_this_week: int
    violations_this_month: int
    high_severity_count: int
    reviewed_count: int
    fine_issued_count: int
    
    # Breakdown by type
    by_type: List[ViolationTypeCount]
    
    # Time series
    daily_stats: List[DailyStatistic]
    
    # Top violators
    top_vehicles: List[Dict[str, Any]]


# ============================================================================
# ERROR SCHEMAS
# ============================================================================

class ErrorResponse(BaseModel):
    """Error response."""
    error: str
    detail: Optional[str] = None
    status_code: int


class ValidationError(BaseModel):
    """Validation error response."""
    field: str
    message: str


# ============================================================================
# FILTER & QUERY SCHEMAS
# ============================================================================

class ViolationFilter(BaseModel):
    """Violation filter criteria for search."""
    violation_type: Optional[ViolationType] = None
    severity: Optional[ViolationSeverity] = None
    vehicle_class: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    is_processed: Optional[bool] = None
    is_reviewed: Optional[bool] = None
    fine_paid: Optional[bool] = None
    
    class Config:
        from_attributes = True


class PaginationParams(BaseModel):
    """Pagination parameters."""
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    sort_by: Optional[str] = "detected_at"
    sort_order: Optional[str] = "desc"  # 'asc' or 'desc'
