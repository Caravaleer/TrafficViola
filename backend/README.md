# Backend API - Traffic Violation Detection System

AI-Powered Smart Traffic Violation Detection Network Backend

## Overview

The backend is a FastAPI RESTful API that:
- Receives frames from edge devices (cameras)
- Accepts ML pipeline violation detections
- Stores violations and metadata in PostgreSQL
- Provides analytics and dashboard data
- Manages user authentication (JWT tokens)
- Handles evidence video storage (local or AWS S3)

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  FastAPI Application (main.py)                              │
├─────────────────────────────────────────────────────────────┤
│  Routes Layer (routes.py)                                   │
│  ├─ Authentication    (/auth/login, /auth/refresh)          │
│  ├─ Users             (/users/create, /users/list)          │
│  ├─ Violations        (/violations/create, /violations/list)│
│  ├─ Analytics         (/analytics, /analytics/daily)        │
│  └─ Frames            (/frames/receive)                     │
├─────────────────────────────────────────────────────────────┤
│  Business Logic Layer                                       │
│  ├─ auth.py           (JWT, password hashing)               │
│  ├─ storage.py        (S3/local storage abstraction)         │
│  └─ models.py         (Pydantic validation schemas)         │
├─────────────────────────────────────────────────────────────┤
│  Data Persistence Layer                                     │
│  ├─ database.py       (SQLAlchemy ORM models)               │
│  └─ PostgreSQL        (Persistent storage)                  │
└─────────────────────────────────────────────────────────────┘
```

## Prerequisites

- Python 3.12+
- PostgreSQL 12+ (or Docker for docker-compose)
- AWS credentials (optional, for S3 storage)

## Installation

### 1. Install Backend Dependencies

```bash
pip install -r requirements-backend.txt
```

### 2. Setup PostgreSQL Database

**Option A: Using Docker Compose (Recommended)**

```bash
cd ..  # Go to project root
docker-compose up -d
```

This starts:
- PostgreSQL database at `localhost:5432`
- pgAdmin (database GUI) at `http://localhost:5050`

**Option B: Local PostgreSQL**

If you have PostgreSQL installed locally, create a database:

```sql
CREATE DATABASE traffic_violations_db;
```

### 3. Initialize Database Schema

```bash
python init_db.py
```

This will:
- Create all tables (User, Violation, Session)
- Create default users (admin, operator, viewer)
- Show login credentials

### 4. Configure Environment

Copy template values in `.env` file and update:

```bash
# .env file
JWT_SECRET_KEY=generate-a-secure-key-here
DATABASE_URL=postgresql://postgres:password@localhost:5432/traffic_violations_db
STORAGE_TYPE=local  # or 's3' for AWS
```

## Running the Server

### Development Mode (with auto-reload)

```bash
python main.py
```

Or:

```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

### Production Mode (Gunicorn)

```bash
gunicorn -w 4 -b 0.0.0.0:8000 main:app --worker-class uvicorn.workers.UvicornWorker
```

## Accessing the API

Once the server is running:

- **API Documentation**: http://localhost:8000/api/docs
- **ReDoc Documentation**: http://localhost:8000/api/redoc
- **Health Check**: http://localhost:8000/api/v1/health

## API Endpoints

### Authentication

```bash
# Login
POST /api/v1/auth/login
{
    "username": "admin",
    "password": "admin@123"
}

# Response
{
    "access_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
    "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
    "expires_in": 1800
}

# Refresh Token
POST /api/v1/auth/refresh
Authorization: Bearer <refresh_token>
```

### Violations

```bash
# Get Violations List
GET /api/v1/violations?page=1&page_size=10
Authorization: Bearer <access_token>

# Get Single Violation
GET /api/v1/violations/{violation_id}
Authorization: Bearer <access_token>

# Create Violation (from ML pipeline)
POST /api/v1/violations
Authorization: Bearer <access_token>
Content-Type: application/json
{
    "violation_id": "VIO_2024_001",
    "violation_type": "overspeeding",
    "severity": "high",
    "track_id": "TRK_123",
    "vehicle_class": "car",
    "detected_at": "2024-01-15T10:30:45Z",
    "evidence_video_url": "s3://bucket/evidence/vid.mp4",
    "ml_confidence": 0.95
}
```

### Analytics

```bash
# Dashboard Analytics
GET /api/v1/analytics
Authorization: Bearer <access_token>

# Response includes:
# - Total violations, today, this week, this month
# - High severity count
# - Violations by type
# - Daily statistics
```

### Users

```bash
# Create New User (admin only)
POST /api/v1/users
Authorization: Bearer <admin_token>
Content-Type: application/json
{
    "username": "newuser",
    "email": "user@traffic.local",
    "full_name": "John Operator",
    "password": "SecurePass123!",
    "role": "operator"
}

# List Users (admin only)
GET /api/v1/users
Authorization: Bearer <admin_token>
```

### Frame Processing

```bash
# Receive Frame from Edge Device
POST /api/v1/frames/receive
Content-Type: application/json
{
    "frame_count": 1234,
    "timestamp": "2024-01-15T10:30:45Z",
    "device_id": "CAM_001",
    "frame_data": "base64_encoded_image_data_here..."
}
```

## Database Schema

### User Table
- `id`: Primary key
- `username`: Unique username
- `email`: User email
- `hashed_password`: bcrypt hashed password
- `role`: admin, operator, or viewer
- `is_active`: Account status
- `created_at`, `updated_at`, `last_login`: Timestamps

### Violation Table
- `id`: Primary key
- `violation_id`: Unique violation identifier
- `violation_type`: overspeeding, helmet, signal_jump, etc.
- `severity`: low, medium, high
- `track_id`: Associated track ID from ML pipeline
- `vehicle_class`: car, truck, bus, motorcycle, person
- `detected_at`: When violation was detected
- `metadata`: JSON metadata from detection
- `evidence_video_url`: URL to evidence video
- `s3_bucket`, `s3_key`: S3 storage location
- `ml_confidence`: Detection confidence (0-1)
- `reviewed_by`, `reviewed_at`: Reviewer information
- `fine_issued`, `fine_paid`: Fine tracking
- `location_name`, `latitude`, `longitude`: Location data

### Session Table
- `id`: Primary key
- `user_id`: Foreign key to User
- `token_jti`: JWT unique identifier
- `expires_at`: Token expiration time
- `is_revoked`: Revocation status

## Environment Configuration

Reference `.env` file for all available configurations:

- **DATABASE_URL**: PostgreSQL connection string
- **JWT_SECRET_KEY**: Secret key for JWT signing
- **STORAGE_TYPE**: local or s3
- **CORS_ORIGINS**: Allowed frontend URLs
- **ML_CONFIDENCE_THRESHOLD**: Minimum detection confidence

## Security

- **Password Security**: Passwords hashed with bcrypt (12 rounds)
- **Authentication**: JWT tokens with 30-minute expiry
- **Authorization**: Role-based access control (admin, operator, viewer)
- **CORS**: Configured for specific frontend origins
- **Storage**: Evidence videos encrypted at rest (optional S3)

### Generating JWT Secret Key

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

## Debugging

### Enable SQL Logging

In `main.py`, change:

```python
engine = create_engine(DATABASE_URL, echo=True)  # Shows all SQL queries
```

### Check Logs

```bash
# View live logs
tail -f ./backend.log

# Check connections
psql -h localhost -U postgres -d traffic_violations_db
```

## Troubleshooting

### Error: "Cannot connect to database"

**Solution**: Make sure PostgreSQL is running and connection string is correct:

```bash
# Test connection
psql postgresql://postgres:password@localhost:5432/traffic_violations_db
```

### Error: "JWT token expired"

**Solution**: Use refresh token to get new access token:

```bash
POST /api/v1/auth/refresh
Authorization: Bearer <refresh_token>
```

### Error: "CORS error from frontend"

**Solution**: Add frontend URL to `.env`:

```
CORS_ORIGINS=http://localhost:3000,http://localhost:5173
```

## Performance Optimization

- **Database Pooling**: SQLAlchemy connection pool (20 connections, max 40 overflow)
- **Query Optimization**: Indexes on frequently queried fields
- **Caching**: Consider Redis for analytics caching
- **Async Processing**: Use Celery for long-running tasks

## Deployment

### Docker Container

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements-backend.txt .
RUN pip install -r requirements-backend.txt

COPY . .

CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:8000", "main:app", \
     "--worker-class", "uvicorn.workers.UvicornWorker"]
```

### Environment Variables for Production

```bash
export DATABASE_URL=postgresql://user:pass@prod-db:5432/traffic_violations_db
export JWT_SECRET_KEY=your-production-secret-key
export STORAGE_TYPE=s3
export AWS_ACCESS_KEY_ID=***
export AWS_SECRET_ACCESS_KEY=***
export HOST=0.0.0.0
export RELOAD=false
```

## Next Steps

1. **Connect Edge Devices**: Configure edge_capture.py to send frames to `/api/v1/frames/receive`
2. **Integrate ML Pipeline**: Connect ML pipeline to send violations to `/api/v1/violations`
3. **Build Frontend**: Create React dashboard consuming these APIs
4. **Setup Monitoring**: Add logging, metrics, and alerting

## Project Structure

```
backend/
├── main.py                 # FastAPI application entry point
├── routes.py               # API route definitions
├── database.py             # SQLAlchemy ORM models
├── models.py               # Pydantic validation schemas
├── auth.py                 # JWT and password management
├── storage.py              # Storage abstraction (S3/local)
├── init_db.py              # Database initialization script
├── .env                    # Configuration (template)
├── requirements-backend.txt # Python dependencies
└── evidence_videos/        # Local storage directory
```

## Support

For issues or questions:
1. Check logs: `LOG_LEVEL=DEBUG python main.py`
2. Review API docs: http://localhost:8000/api/docs
3. Check database: pgAdmin at http://localhost:5050
