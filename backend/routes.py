"""
API Routes - Phase 3 & Phase 5
Purpose: RESTful API endpoints for the traffic violation system.

Endpoints:
- Authentication: POST /auth/login, POST /auth/logout, POST /auth/refresh
- Users: POST /users, GET /users, GET /users/{id}
- Violations: GET /violations, GET /violations/{id}, POST /violations
- Analytics: GET /analytics, GET /analytics/daily
- Frames: POST /frames (from edge device)
"""

from fastapi import APIRouter, HTTPException, Depends, status, Query
from fastapi.security import HTTPBearer, HTTPAuthCredentials
from sqlalchemy.orm import Session
from sqlalchemy import desc, func, and_
from typing import Optional, List
from datetime import datetime, timezone, timedelta
import logging

from database import User, Violation, ViolationType, ViolationSeverity
from models import (
    UserCreate, UserResponse, UserUpdate, TokenResponse, LoginRequest,
    ViolationCreate, ViolationResponse, ViolationListResponse, ViolationFilter,
    AnalyticsResponse, ViolationTypeCount, DailyStatistic, ErrorResponse, FrameData
)
from auth import PasswordManager, TokenManager, get_password_hash, verify_password, create_token_pair
from storage import get_storage_manager

logger = logging.getLogger(__name__)

# Create routers
auth_router = APIRouter(prefix="/auth", tags=["Authentication"])
users_router = APIRouter(prefix="/users", tags=["Users"])
violations_router = APIRouter(prefix="/violations", tags=["Violations"])
analytics_router = APIRouter(prefix="/analytics", tags=["Analytics"])
frames_router = APIRouter(prefix="/frames", tags=["Frame Processing"])

security = HTTPBearer()


# ============================================================================
# DEPENDENCY INJECTIONS
# ============================================================================

def get_current_user(credentials: HTTPAuthCredentials = Depends(security)):
    """
    Extract current user from JWT token.
    """
    token_manager = TokenManager()
    user = token_manager.extract_user_from_token(credentials.credentials)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return user


def get_current_admin(current_user = Depends(get_current_user)):
    """
    Verify user is admin.
    """
    if current_user['role'] not in ['admin']:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    return current_user


def get_current_operator(current_user = Depends(get_current_user)):
    """
    Verify user is admin or operator.
    """
    if current_user['role'] not in ['admin', 'operator']:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Operator or Admin access required"
        )
    return current_user


# ============================================================================
# AUTHENTICATION ENDPOINTS
# ============================================================================

@auth_router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest, db: Session = Depends(get_db)):
    """
    Login with username and password.
    
    Returns access token and refresh token.
    """
    # Find user
    user = db.query(User).filter(User.username == request.username).first()
    
    if not user or not verify_password(request.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password"
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled"
        )
    
    # Update last login
    user.last_login = datetime.now(timezone.utc)
    db.commit()
    
    # Create tokens
    token_manager = TokenManager()
    access_token = token_manager.create_access_token(
        subject=user.username,
        user_id=user.id,
        role=user.role
    )
    
    refresh_token = token_manager.create_refresh_token(
        subject=user.username,
        user_id=user.id
    )
    
    logger.info(f"User logged in: {user.username} (ID: {user.id})")
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=30 * 60  # 30 minutes
    )


@auth_router.post("/refresh", response_model=TokenResponse)
async def refresh_token(credentials: HTTPAuthCredentials = Depends(security)):
    """
    Refresh access token using refresh token.
    """
    token_manager = TokenManager()
    
    try:
        payload = token_manager.verify_token(credentials.credentials)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )
    
    if payload.get('type') != 'refresh':
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not a refresh token"
        )
    
    # Create new access token
    new_access_token = token_manager.create_access_token(
        subject=payload['sub'],
        user_id=payload['user_id'],
        role=payload.get('role', 'viewer')
    )
    
    return TokenResponse(
        access_token=new_access_token,
        refresh_token=credentials.credentials,  # Same refresh token
        expires_in=30 * 60
    )


@auth_router.post("/logout")
async def logout(current_user = Depends(get_current_user)):
    """
    Logout user (client should discard token).
    """
    logger.info(f"User logged out: {current_user['username']}")
    return {"message": "Logged out successfully"}


# ============================================================================
# USER MANAGEMENT ENDPOINTS
# ============================================================================

@users_router.post("", response_model=UserResponse)
async def create_user(
    user: UserCreate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_admin)
):
    """
    Create new user (admin only).
    """
    # Check if user exists
    existing = db.query(User).filter(User.username == user.username).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already exists"
        )
    
    existing_email = db.query(User).filter(User.email == user.email).first()
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already exists"
        )
    
    # Create user
    new_user = User(
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        hashed_password=get_password_hash(user.password),
        role=user.role
    )
    
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    logger.info(f"New user created: {user.username} by {current_user['username']}")
    
    return new_user


@users_router.get("", response_model=List[UserResponse])
async def list_users(
    db: Session = Depends(get_db),
    current_user = Depends(get_current_admin)
):
    """
    List all users (admin only).
    """
    users = db.query(User).all()
    return users


@users_router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Get user details.
    """
    user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Users can only view their own info unless admin
    if current_user['user_id'] != user_id and current_user['role'] != 'admin':
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view other user's information"
        )
    
    return user


# ============================================================================
# VIOLATION ENDPOINTS
# ============================================================================

@violations_router.get("", response_model=ViolationListResponse)
async def list_violations(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    violation_type: Optional[str] = None,
    severity: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    List violations with filters and pagination.
    """
    query = db.query(Violation)
    
    # Apply filters
    if violation_type:
        query = query.filter(Violation.violation_type == violation_type)
    
    if severity:
        query = query.filter(Violation.severity == severity)
    
    if start_date:
        query = query.filter(Violation.detected_at >= start_date)
    
    if end_date:
        query = query.filter(Violation.detected_at <= end_date)
    
    # Count total
    total = query.count()
    
    # Pagination
    skip = (page - 1) * page_size
    violations = query.order_by(desc(Violation.detected_at)).offset(skip).limit(page_size).all()
    
    return ViolationListResponse(
        total=total,
        page=page,
        page_size=page_size,
        violations=violations
    )


@violations_router.get("/{violation_id}", response_model=ViolationResponse)
async def get_violation(
    violation_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Get violation details by ID.
    """
    violation = db.query(Violation).filter(Violation.id == violation_id).first()
    
    if not violation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Violation not found"
        )
    
    return violation


@violations_router.post("", response_model=ViolationResponse)
async def create_violation(
    violation: ViolationCreate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_operator)
):
    """
    Create violation record (from ML pipeline).
    """
    # Check if violation_id already exists
    existing = db.query(Violation).filter(Violation.violation_id == violation.violation_id).first()
    if existing:
        logger.warning(f"Duplicate violation ID: {violation.violation_id}")
        return existing
    
    # Create violation
    new_violation = Violation(
        violation_id=violation.violation_id,
        violation_type=violation.violation_type,
        severity=violation.severity,
        track_id=violation.track_id,
        vehicle_class=violation.vehicle_class,
        detected_at=violation.detected_at,
        metadata=str(violation.metadata) if violation.metadata else None,
        evidence_video_url=violation.evidence_video_url,
        evidence_frames_count=violation.evidence_frames_count,
        s3_bucket=violation.s3_bucket,
        s3_key=violation.s3_key,
        ml_confidence=violation.ml_confidence,
        location_name=violation.location_name,
        latitude=violation.latitude,
        longitude=violation.longitude
    )
    
    db.add(new_violation)
    db.commit()
    db.refresh(new_violation)
    
    logger.info(f"Violation created: {violation.violation_id} ({violation.violation_type})")
    
    return new_violation


@violations_router.put("/{violation_id}", response_model=ViolationResponse)
async def update_violation(
    violation_id: int,
    violation_update,  # Should be ViolationUpdate but depends on imports
    db: Session = Depends(get_db),
    current_user = Depends(get_current_operator)
):
    """
    Update violation record.
    """
    violation = db.query(Violation).filter(Violation.id == violation_id).first()
    
    if not violation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Violation not found"
        )
    
    # Update fields
    update_data = violation_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(violation, field, value)
    
    if violation_update.is_reviewed:
        violation.reviewed_by = current_user['user_id']
        violation.reviewed_at = datetime.now(timezone.utc)
    
    db.commit()
    db.refresh(violation)
    
    logger.info(f"Violation updated: {violation.violation_id}")
    
    return violation


# ============================================================================
# ANALYTICS ENDPOINTS
# ============================================================================

@analytics_router.get("", response_model=AnalyticsResponse)
async def get_analytics(
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Get dashboard analytics.
    """
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = now - timedelta(days=7)
    month_start = now - timedelta(days=30)
    
    # Total violations
    total = db.query(func.count(Violation.id)).scalar() or 0
    today = db.query(func.count(Violation.id)).filter(
        Violation.detected_at >= today_start
    ).scalar() or 0
    week = db.query(func.count(Violation.id)).filter(
        Violation.detected_at >= week_start
    ).scalar() or 0
    month = db.query(func.count(Violation.id)).filter(
        Violation.detected_at >= month_start
    ).scalar() or 0
    
    # By severity
    high_severity = db.query(func.count(Violation.id)).filter(
        Violation.severity == ViolationSeverity.HIGH
    ).scalar() or 0
    
    # By type
    by_type_query = db.query(
        Violation.violation_type,
        func.count(Violation.id)
    ).group_by(Violation.violation_type).all()
    
    by_type = []
    type_count = {t[0]: t[1] for t in by_type_query}
    for vtype in ViolationType:
        count = type_count.get(vtype, 0)
        percentage = (count / total * 100) if total > 0 else 0
        by_type.append(ViolationTypeCount(
            type=vtype,
            count=count,
            percentage=percentage
        ))
    
    # Daily stats (last 30 days)
    daily_stats = []
    for i in range(30, -1, -1):
        day = now - timedelta(days=i)
        day_start = day.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)
        
        daily_count = db.query(func.count(Violation.id)).filter(
            and_(
                Violation.detected_at >= day_start,
                Violation.detected_at < day_end
            )
        ).scalar() or 0
        
        if daily_count > 0:
            daily_stats.append(DailyStatistic(
                date=day.strftime('%Y-%m-%d'),
                total_violations=daily_count,
                overspeeding=0,  # TODO: implement breakdown
                helmet=0,
                signal_jump=0,
                high_severity=0,
                medium_severity=0,
                low_severity=0
            ))
    
    return AnalyticsResponse(
        total_violations=total,
        violations_today=today,
        violations_this_week=week,
        violations_this_month=month,
        high_severity_count=high_severity,
        reviewed_count=db.query(func.count(Violation.id)).filter(
            Violation.is_reviewed == True
        ).scalar() or 0,
        fine_issued_count=db.query(func.count(Violation.id)).filter(
            Violation.fine_issued == True
        ).scalar() or 0,
        by_type=by_type,
        daily_stats=daily_stats,
        top_vehicles=[]
    )


# ============================================================================
# FRAME PROCESSING ENDPOINTS
# ============================================================================

@frames_router.post("/receive")
async def receive_frame(
    frame: FrameData,
    db: Session = Depends(get_db)
):
    """
    Receive frame from edge device.
    
    In production, this would:
    1. Decode the base64 frame
    2. Pass to ML pipeline
    3. Store any detections
    4. Return processing status
    """
    logger.info(f"Frame received: {frame.frame_count}, size={len(frame.frame_data)}")
    
    return {
        "status": "received",
        "frame_count": frame.frame_count,
        "message": "Frame queued for processing"
    }


# ============================================================================
# HEALTH CHECK
# ============================================================================

@APIRouter().get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "ok",
        "service": "Traffic Violation Detection API",
        "version": "1.0.0"
    }


# Placeholder for database dependency
def get_db():
    """Database session dependency."""
    # This would be implemented with SQLAlchemy
    pass
