"""
Main FastAPI Application - Phase 3 Backend
Purpose: Core application factory, middleware setup, and server initialization.

This file serves as the entry point for the AI-Powered Smart Traffic Violation Detection Network.
It initializes:
- Database connection and session management
- FastAPI application with CORS middleware
- Request/response logging
- Exception handling
- Startup/shutdown events
- Route registration
"""

import os
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
import uvicorn

from database import Base, User, Violation, ViolationType, ViolationSeverity
from auth import PasswordManager
from routes import auth_router, users_router, violations_router, analytics_router, frames_router
from routes import health_check

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ============================================================================
# DATABASE SETUP
# ============================================================================

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:password@localhost:5432/traffic_violations_db"
)

# Create SQLAlchemy engine with connection pooling
engine = create_engine(
    DATABASE_URL,
    poolclass=QueuePool,
    pool_size=20,
    max_overflow=40,
    pool_pre_ping=True,
    echo=False  # Set to True for SQL debugging
)

# Session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    expire_on_commit=False
)


def get_db():
    """Database dependency injection for routes."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Patch the routes.get_db function (workaround for circular imports)
import routes
routes.get_db = get_db


# ============================================================================
# STARTUP/SHUTDOWN EVENTS
# ============================================================================

async def init_db():
    """
    Initialize database tables and create default admin user if needed.
    """
    logger.info("Initializing database...")
    
    try:
        # Create all tables
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables created successfully")
        
        # Create default admin user if it doesn't exist
        db = SessionLocal()
        try:
            admin = db.query(User).filter(User.username == "admin").first()
            if not admin:
                logger.info("Creating default admin user...")
                admin_password = os.getenv("ADMIN_PASSWORD", "admin@123")
                admin_user = User(
                    username="admin",
                    email="admin@traffic.local",
                    full_name="Administrator",
                    hashed_password=PasswordManager.hash_password(admin_password),
                    role="admin",
                    is_active=True
                )
                db.add(admin_user)
                db.commit()
                logger.info("Default admin user created (change password: admin@123)")
            else:
                logger.info("Admin user already exists")
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"Database initialization failed: {str(e)}")
        raise


async def on_startup():
    """Run on application startup."""
    logger.info("=" * 80)
    logger.info("AI-Powered Smart Traffic Violation Detection Network - Starting")
    logger.info("=" * 80)
    
    try:
        await init_db()
        logger.info("✓ Database initialized")
    except Exception as e:
        logger.error(f"✗ Startup failed: {str(e)}")
        raise
    
    logger.info("Application ready to receive requests")


async def on_shutdown():
    """Run on application shutdown."""
    logger.info("Shutting down application...")
    logger.info("Database connections closed")


# ============================================================================
# FASTAPI APPLICATION FACTORY
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Context manager for application lifespan.
    Handles startup and shutdown events.
    """
    # Startup
    await on_startup()
    yield
    # Shutdown
    await on_shutdown()


# Create FastAPI application
app = FastAPI(
    title="Traffic Violation Detection API",
    description="AI-Powered Smart Traffic Violation Detection Network",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan
)

# ============================================================================
# MIDDLEWARE SETUP
# ============================================================================

# CORS Middleware - Allow cross-origin requests from frontend
allowed_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:3000,http://localhost:5173,http://127.0.0.1:3000"
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["*"],
)

# Trusted Host Middleware - Security
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["*"]  # Configure based on deployment
)


# ============================================================================
# REQUEST/RESPONSE LOGGING MIDDLEWARE
# ============================================================================

@app.middleware("http")
async def log_requests(request: Request, call_next):
    """
    Log all HTTP requests and responses.
    """
    start_time = datetime.now(timezone.utc)
    
    # Log request
    body = ""
    if request.method in ["POST", "PUT", "PATCH"]:
        try:
            body = await request.body()
            body = body.decode('utf-8')[:200]  # Truncate for logging
        except:
            pass
    
    logger.info(
        f"{request.method} {request.url.path} - "
        f"Client: {request.client.host if request.client else 'unknown'}"
    )
    
    # Process request
    try:
        response = await call_next(request)
    except Exception as exc:
        logger.error(f"Request failed: {str(exc)}")
        raise
    
    # Log response
    duration = (datetime.now(timezone.utc) - start_time).total_seconds()
    logger.info(
        f"{request.method} {request.url.path} - "
        f"Status: {response.status_code} - "
        f"Duration: {duration:.3f}s"
    )
    
    return response


# ============================================================================
# EXCEPTION HANDLERS
# ============================================================================

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """
    Handle unexpected exceptions.
    """
    logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error",
            "error_type": exc.__class__.__name__
        }
    )


# ============================================================================
# ROUTE REGISTRATION
# ============================================================================

# Register routers with API prefix
app.include_router(auth_router, prefix="/api/v1")
app.include_router(users_router, prefix="/api/v1")
app.include_router(violations_router, prefix="/api/v1")
app.include_router(analytics_router, prefix="/api/v1")
app.include_router(frames_router, prefix="/api/v1")


# ============================================================================
# ROOT & HEALTH ENDPOINTS
# ============================================================================

@app.get("/", tags=["Root"])
async def root():
    """
    Root endpoint with API information.
    """
    return {
        "service": "AI-Powered Smart Traffic Violation Detection Network",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "api_docs": "/api/docs",
            "api_redoc": "/api/redoc",
            "auth": "/api/v1/auth",
            "violations": "/api/v1/violations",
            "analytics": "/api/v1/analytics",
            "frames": "/api/v1/frames",
            "users": "/api/v1/users"
        }
    }


@app.get("/api/v1/health", tags=["Health"])
async def health():
    """
    Health check endpoint.
    """
    try:
        # Verify database connection
        db = SessionLocal()
        db.execute("SELECT 1")
        db.close()
        
        db_status = "ok"
    except Exception as e:
        logger.error(f"Database health check failed: {str(e)}")
        db_status = "error"
    
    return {
        "status": "ok",
        "service": "Traffic Violation Detection API",
        "version": "1.0.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": db_status,
        "uptime_seconds": 0  # Would track actual uptime in production
    }


# ============================================================================
# DEVELOPMENT SERVER
# ============================================================================

def start_dev_server(host="127.0.0.1", port=8000, reload=True):
    """
    Start development server with uvicorn.
    
    Usage:
        python main.py
    
    Or programmatically:
        from main import app, start_dev_server
        start_dev_server()
    """
    logger.info(f"Starting development server on {host}:{port}")
    
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info",
        access_log=True
    )


# ============================================================================
# PRODUCTION WSGI APPLICATION
# ============================================================================

# For production servers like Gunicorn
# Usage: gunicorn -w 4 -b 0.0.0.0:8000 main:app --workers=4 --worker-class uvicorn.workers.UvicornWorker

if __name__ == "__main__":
    # Development mode
    import sys
    
    # Parse command line arguments
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    reload = os.getenv("RELOAD", "true").lower() == "true"
    
    logger.info(f"Starting Traffic Violation Detection API")
    logger.info(f"  Host: {host}")
    logger.info(f"  Port: {port}")
    logger.info(f"  Reload: {reload}")
    logger.info(f"  Database: {DATABASE_URL.split('@')[1] if '@' in DATABASE_URL else 'unknown'}")
    
    start_dev_server(host=host, port=port, reload=reload)
