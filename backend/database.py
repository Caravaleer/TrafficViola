"""
Database Models - Phase 3
Purpose: SQLAlchemy ORM models for PostgreSQL database.

Tables:
- users: Admin users for the traffic system
- violations: Detected traffic violations with evidence links
- sessions: JWT session tracking (optional)
"""

from sqlalchemy import Column, Integer, String, DateTime, Float, Boolean, Enum, ForeignKey, Text, LargeBinary
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
import enum

Base = declarative_base()


class User(Base):
    """Admin user model for authentication."""
    
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    full_name = Column(String(100))
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(20), default='operator')  # 'admin', 'operator', 'viewer'
    is_active = Column(Boolean, default=True)
    is_superuser = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), 
                       onupdate=lambda: datetime.now(timezone.utc))
    last_login = Column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    violations_created = relationship("Violation", back_populates="created_by_user", foreign_keys="Violation.created_by")
    
    def __repr__(self):
        return f"<User(id={self.id}, username='{self.username}', role='{self.role}')>"


class ViolationType(str, enum.Enum):
    """Enumeration for violation types."""
    OVERSPEEDING = "overspeeding"
    HELMET = "helmet"
    SIGNAL_JUMP = "signal_jump"
    PARKING = "parking"
    LANE_CROSSING = "lane_crossing"
    OTHER = "other"


class ViolationSeverity(str, enum.Enum):
    """Enumeration for violation severity."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Violation(Base):
    """Traffic violation record model."""
    
    __tablename__ = "violations"
    
    id = Column(Integer, primary_key=True, index=True)
    violation_id = Column(String(100), unique=True, index=True, nullable=False)  # Unique external ID
    violation_type = Column(
        Enum(ViolationType), 
        default=ViolationType.OTHER, 
        nullable=False,
        index=True
    )
    severity = Column(
        Enum(ViolationSeverity),
        default=ViolationSeverity.MEDIUM,
        nullable=False
    )
    
    # Vehicle/Track Information
    track_id = Column(Integer, index=True)
    vehicle_class = Column(String(50))  # 'car', 'motorcycle', 'truck', etc.
    license_plate = Column(String(20), nullable=True, index=True)
    
    # Location/Timing Information
    location_name = Column(String(200), nullable=True)  # e.g., "Main Street, Junction 5"
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    detected_at = Column(DateTime(timezone=True), nullable=False, index=True)
    
    # Violation Metadata (stored as JSON)
    metadata = Column(Text, nullable=True)  # JSON string with violation-specific data
    # Examples:
    # Speed: {"detected_speed_kmh": 75.5, "speed_limit_kmh": 60, "excess_speed_kmh": 15.5}
    # Helmet: {"helmet_confidence": 0.85, "rider_center": [640, 480]}
    # Signal: {"signal_state": "RED", "crossing_frame": 150}
    
    # Evidence/Attachment
    evidence_video_url = Column(String(500), nullable=True)  # S3 or local URL
    evidence_frames_count = Column(Integer, default=0)  # Number of frames in evidence clip
    thumbnail_url = Column(String(500), nullable=True)  # Thumbnail image URL
    
    # Cloud Storage
    s3_bucket = Column(String(100), nullable=True)
    s3_key = Column(String(500), nullable=True)
    is_uploaded = Column(Boolean, default=False)
    
    # Processing Status
    is_processed = Column(Boolean, default=False)
    is_reviewed = Column(Boolean, default=False)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    reviewed_by = Column(Integer, ForeignKey('users.id'), nullable=True)
    
    # Fine Status
    fine_issued = Column(Boolean, default=False)
    fine_amount = Column(Float, nullable=True)
    fine_currency = Column(String(3), default='USD')
    fine_paid = Column(Boolean, default=False)
    
    # Metadata
    ml_confidence = Column(Float, nullable=True)  # ML model confidence score (0-1)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
                       onupdate=lambda: datetime.now(timezone.utc))
    notes = Column(Text, nullable=True)  # Admin notes
    
    # Relationships
    created_by_user = relationship("User", back_populates="violations_created", foreign_keys=[reviewed_by])
    
    def __repr__(self):
        return (f"<Violation(id={self.id}, type={self.violation_type}, "
                f"vehicle={self.vehicle_class}, severity={self.severity})>")


class Session(Base):
    """JWT session tracking (optional - for token revocation)."""
    
    __tablename__ = "sessions"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    token_jti = Column(String(255), unique=True, index=True, nullable=False)  # JWT JTI claim
    ip_address = Column(String(50), nullable=True)
    user_agent = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    is_revoked = Column(Boolean, default=False)
    
    def __repr__(self):
        return f"<Session(user_id={self.user_id}, created_at={self.created_at})>"
