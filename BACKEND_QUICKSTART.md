# BACKEND DEPLOYMENT QUICK START GUIDE

## Phase 3: Complete Backend Implementation

This guide walks through setting up and running the complete backend API for the Traffic Violation Detection System.

## Files Created

### Core Application Files
- **main.py** (400+ lines): FastAPI application factory
  - Database connection pooling
  - CORS and security middleware
  - Request/response logging
  - Startup/shutdown events
  - Health check endpoint

- **routes.py** (500+ lines): All API endpoints
  - Authentication routes (/auth/login, /auth/refresh)
  - User management routes (/users)
  - Violation CRUD routes (/violations)
  - Analytics routes (/analytics)
  - Frame reception routes (/frames)

### Setup & Configuration Files
- **init_db.py** (300+ lines): Database initialization script
  - Connection testing
  - Table creation
  - Default user seeding
  - Schema verification

- **requirements-backend.txt**: Backend-specific dependencies
- **docker-compose.yml**: PostgreSQL + pgAdmin setup
- **.env**: Complete configuration template with documentation
- **README.md**: Comprehensive backend documentation

### Existing Files (Already Created in Previous Phases)
- **database.py**: SQLAlchemy ORM models
- **models.py**: Pydantic validation schemas
- **auth.py**: JWT and password management
- **storage.py**: S3/local storage abstraction

## Quick Start (5 Steps)

### Step 1: Start PostgreSQL

```bash
cd /path/to/traffic_hack

# Start database with Docker
docker-compose up -d

# Verify it's running
docker-compose ps

# Check logs if needed
docker-compose logs postgres
```

**What this does:**
- Starts PostgreSQL at `localhost:5432`
- Starts pgAdmin GUI at `http://localhost:5050`
- Creates persistent volume for data

### Step 2: Install Backend Dependencies

```bash
pip install -r requirements-backend.txt
```

**Or for development with extras:**

```bash
pip install -r requirements-backend.txt[dev]
```

### Step 3: Initialize Database

```bash
cd backend
python init_db.py
```

**Output shows:**
- ✓ Database connection successful
- ✓ Database tables created
- ✓ Default users created:
  - admin / admin@123
  - operator / operator@123
  - viewer / viewer@123

### Step 4: Start Backend Server

```bash
cd backend
python main.py
```

**Or with custom port:**

```bash
PORT=8000 HOST=0.0.0.0 python main.py
```

### Step 5: Access API Documentation

Open browser and navigate to:

```
http://localhost:8000/api/docs
```

You should see:
- Interactive API documentation (Swagger UI)
- All endpoints listed with parameters
- Try-it-out feature for testing

## Testing the API

### 1. Login

```bash
curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "admin",
    "password": "admin@123"
  }'

# Response
{
  "access_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "expires_in": 1800
}
```

### 2. Create a Violation

```bash
ADMIN_TOKEN="your_token_from_step_1"

curl -X POST "http://localhost:8000/api/v1/violations" \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "violation_id": "VIO_2024_001",
    "violation_type": "overspeeding",
    "severity": "high",
    "track_id": "TRK_123",
    "vehicle_class": "car",
    "detected_at": "2024-01-15T10:30:45Z",
    "evidence_video_url": "s3://bucket/evidence/video.mp4",
    "ml_confidence": 0.95
  }'
```

### 3. Get Analytics

```bash
curl -X GET "http://localhost:8000/api/v1/analytics" \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```

### 4. List Violations

```bash
curl -X GET "http://localhost:8000/api/v1/violations?page=1&page_size=10" \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```

## Architecture Overview

```
                    ┌─────────────────────────────────┐
                    │       FRONTEND (React)           │
                    │       Port 3000/5173             │
                    └──────────────┬──────────────────┘
                                   │ HTTP/HTTPS
                    ┌──────────────▼──────────────────┐
                    │    BACKEND API (FastAPI)        │
                    │    main.py - Port 8000          │
                    └──────────────┬──────────────────┘
                                   │
                ┌──────────────────┼──────────────────┐
                │                  │                  │
                │                  │                  │
    ┌───────────▼──┐   ┌──────────▼────┐   ┌────────▼────────┐
    │ PostgreSQL   │   │  S3 Storage   │   │  Local Storage  │
    │ :5432        │   │  (Optional)   │   │  ./evidence_*   │
    └──────────────┘   └───────────────┘   └─────────────────┘
                                   ▲
                                   │ Frame ingestion
                    ┌──────────────┴──────────────────┐
                    │   EDGE DEVICES (Cameras)       │
                    │   edge_capture.py - Port 8001  │
                    └────────────────────────────────┘
                                   │
                                   │ Frame processing
                    ┌──────────────▼──────────────────┐
                    │   ML PIPELINE (YOLOv8)         │
                    │   ml_pipeline/main_pipeline.py  │
                    │   - Detection                   │
                    │   - Tracking                    │
                    │   - Violations                  │
                    │   - Evidence Videos             │
                    └────────────────────────────────┘
```

## Configuration

### Critical Settings in `.env`

```bash
# Database connection (REQUIRED)
DATABASE_URL=postgresql://postgres:password@localhost:5432/traffic_violations_db

# JWT secret (REQUIRED - generate with: python -c "import secrets; print(secrets.token_urlsafe(32))")
JWT_SECRET_KEY=your-secret-key-here

# Storage backend
STORAGE_TYPE=local              # local or s3
LOCAL_STORAGE_PATH=./evidence_videos

# Server
HOST=127.0.0.1                 # 0.0.0.0 for remote access
PORT=8000
RELOAD=true                     # Set to false in production
```

### Optional AWS S3 Configuration

```bash
STORAGE_TYPE=s3
AWS_ACCESS_KEY_ID=your_key
AWS_SECRET_ACCESS_KEY=your_secret
AWS_REGION=us-east-1
S3_BUCKET_NAME=traffic-violations-evidence
```

## Stopping Services

### Stop Backend Server

```bash
# Ctrl+C in terminal where it's running
```

### Stop Database

```bash
docker-compose down              # Stop but keep data
docker-compose down -v           # Stop and remove volumes (deletes database)
```

## Troubleshooting

### Issue: "Cannot connect to database"

**Symptoms:** `Error connecting to postgresql://...`

**Solution:**
```bash
# Check if PostgreSQL is running
docker-compose ps

# View SQL logs
docker-compose logs postgres

# Check if port 5432 is in use
netstat -an | findstr 5432
```

### Issue: "Port 8000 already in use"

```bash
# Run on different port
PORT=8001 python main.py

# Or kill process using port 8000
netstat -ano | findstr 8000
taskkill /PID <PID> /F          # Windows
kill -9 <PID>                   # Linux/Mac
```

### Issue: "CORS error from frontend"

**Solution:** Update `.env`:

```bash
CORS_ORIGINS=http://localhost:3000,http://localhost:5173,http://your-domain.com
```

### Issue: "JWT tokens not working"

```bash
# Check that JWT_SECRET_KEY is set
echo $JWT_SECRET_KEY

# Generate new secret if needed
python -c "import secrets; print(secrets.token_urlsafe(32))"

# Update .env and restart server
```

## Database Access

### Using psql (Command Line)

```bash
psql postgresql://postgres:password@localhost:5432/traffic_violations_db

# Useful commands
\dt                             # List tables  
\d violations                   # Describe violations table
SELECT COUNT(*) FROM violation; # Count violations
```

### Using pgAdmin (GUI)

1. Open http://localhost:5050
2. Login: admin@traffic.local / admin
3. Add server:
   - Host: postgres
   - Port: 5432
   - Username: postgres
   - Password: password

## Performance Tips

1. **Database Indexing:**
   - Violations table indexed on `detected_at`, `violation_type`
   - User table indexed on `username`, `email`

2. **Connection Pooling:**
   - Min: 20 connections
   - Max overflow: 40
   - Adjust in `main.py` if needed

3. **Caching:**
   - Consider Redis for analytics queries
   - Cache violation type counts

4. **Async Processing:**
   - Use background tasks for video processing
   - Consider Celery for distributed tasks

## Next Phase: Frontend

The backend is now ready for a React frontend to consume these APIs:

```
POST /api/v1/auth/login              → Login screen
GET  /api/v1/violations              → Violations list
GET  /api/v1/violations/{id}         → Violation detail
GET  /api/v1/analytics               → Dashboard
```

## Logs & Debugging

### Enable debug logging

```bash
LOG_LEVEL=DEBUG python main.py
```

### Show SQL queries

In `main.py`, change:
```python
engine = create_engine(DATABASE_URL, echo=True)
```

### Check running services

```bash
# Backend
curl http://localhost:8000/api/v1/health

# Database
pg_isready -h localhost -p 5432

# pgAdmin
curl http://localhost:5050
```

## Production Deployment

When ready to deploy:

1. **Set environment variables:**

```bash
export DATABASE_URL=postgresql://prod-user:prod-pass@prod-db:5432/violations
export JWT_SECRET_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(32))")
export STORAGE_TYPE=s3
export RELOAD=false
export HOST=0.0.0.0
```

2. **Run with Gunicorn:**

```bash
gunicorn -w 4 -b 0.0.0.0:8000 main:app \
    --worker-class uvicorn.workers.UvicornWorker \
    --access-logfile - \
    --error-logfile -
```

3. **Use Docker:**

```bash
docker build -t traffic-api .
docker run -p 8000:8000 \
    -e DATABASE_URL=postgresql://... \
    -e JWT_SECRET_KEY=... \
    traffic-api
```

## Summary

✅ **Phase 3 Backend Complete:**
- FastAPI application with all core endpoints
- Database models (User, Violation, Session)
- Authentication with JWT tokens
- Storage abstraction (S3/local)
- Docker Compose for PostgreSQL
- Comprehensive documentation
- Database initialization script

**Next Steps:**
1. Test all endpoints in Swagger UI
2. Integrate with edge device capture (edge_capture.py)
3. Connect ML pipeline (ml_pipeline/main_pipeline.py)
4. Build React frontend

**Status:**
- ✅ Phase 1: Edge Device (Complete)
- ✅ Phase 2: ML Pipeline (Complete)
- ✅ Phase 3: Backend API (Complete)
- ⏳ Phase 4: React Frontend (Next)
- ⏳ Phase 5: Security & Deployment (Later)
