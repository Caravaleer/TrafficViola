# INTEGRATION GUIDE - Connecting All Phases

Complete guide for connecting Phase 1 (Edge Device), Phase 2 (ML Pipeline), and Phase 3 (Backend API)

---

## System Architecture Overview

```
┌──────────────────────────────────────────────────────────────────────┐
│                     AI-Powered Traffic Detection                     │
│                       Complete System Flow                           │
└──────────────────────────────────────────────────────────────────────┘

Phase 1: Edge Device        Phase 2: ML Pipeline       Phase 3: Backend
     │                            │                          │
     ▼                            ▼                          ▼
┌──────────────┐         ┌─────────────────┐        ┌──────────────────┐
│   Cameras    │         │  YOLOv8         │        │  FastAPI Server  │
│   (Webcam)   │ ──▶ MP4  Detection        │ ──▶ REST API          │
│              │         │  Tracking       │        │  PostgreSQL      │
└──────────────┘         │  Violations     │        │  Storage (S3)    │
                         │  Evidence       │        │  JWT Auth        │
                         │  Video Gen      │        │  Analytics       │
                         └─────────────────┘        └──────────────────┘
                               │                            ▲
                               │                            │
                               └────────────────────────────┘
                                  HTTP POST
                             /api/v1/violations

                               ┌─────────────────┐
                               │  React Frontend │
                               │  Dashboard      │
                               │  (Phase 4)      │
                               └─────────────────┘
```

---

## Step 1: Setup Infrastructure

### 1.1 Start Database

```bash
# From project root
docker-compose up -d

# Verify it's running
docker-compose ps
# Should show: postgres and pgadmin running
```

### 1.2 Initialize Database

```bash
cd backend
python init_db.py

# Output should show:
# ✓ Database connection successful
# ✓ Database tables created
# ✓ Default users created
```

### 1.3 Start Backend API

```bash
cd backend
python main.py

# Output:
# INFO:     Uvicorn running on http://127.0.0.1:8000
# INFO:     Application startup complete
```

**Verify it's working:**
```bash
curl http://localhost:8000/api/v1/health
# Response: {"status":"ok","service":"Traffic Violation Detection API",...}
```

---

## Step 2: Configure & Run Phase 1 (Edge Device)

### 2.1 Update Edge Device Configuration

Edit `edge_device/.env`:

```env
CAMERA_ID=1                              # Your camera ID
FRAME_WIDTH=1280
FRAME_HEIGHT=720
FPS=30
JPEG_QUALITY=80
BACKEND_URL=http://127.0.0.1:8000       # Backend API URL
BACKEND_FRAMES_ENDPOINT=/api/v1/frames/receive
```

### 2.2 Run Edge Device Capture

```bash
cd edge_device
python edge_capture.py

# Output:
# [Webcam] connected: width=1280, height=720
# [Frame] Sent 100 frames to backend
# [Frame] Sent 200 frames to backend
```

**What it does:**
- Captures frames from webcam
- Compresses to JPEG (quality 80)
- Sends to backend at `/api/v1/frames/receive`
- Logs statistics every 100 frames

---

## Step 3: Configure & Run Phase 2 (ML Pipeline)

### 3.1 Update ML Pipeline Configuration

Edit `ml_pipeline/.env`:

```env
# Database connection (for storing violations)
DATABASE_URL=postgresql://postgres:password@localhost:5432/traffic_violations_db

# Backend API for sending violations
BACKEND_URL=http://127.0.0.1:8000
BACKEND_VIOLATIONS_ENDPOINT=/api/v1/violations

# ML models
YOLO_MODEL=yolov8m.pt
CONFIDENCE_THRESHOLD=0.5
SPEED_THRESHOLD_KMH=60

# Storage
STORAGE_TYPE=local
EVIDENCE_VIDEO_PATH=./evidence_videos

# Authentication to backend
BACKEND_USERNAME=operator
BACKEND_PASSWORD=operator@123
```

### 3.2 Run ML Pipeline

```bash
cd ml_pipeline
python main_pipeline.py

# Output:
# [Pipeline] Initializing components...
# [Detector] YOLOv8 model loaded (GPU: True)
# [Tracker] ByteTrack initialized
# [Pipeline] Ready to process frames
```

**What it does:**
- Reads frames from video source
- Runs YOLO detection
- Tracks vehicles
- Detects violations (speed, helmet, signals)
- Generates evidence videos
- Sends violations to backend API

---

## Step 4: Integration Workflow

### 4.1 Frame Flow

```
Edge Device (Phase 1)
    ↓
Captures frame from camera
    ↓
Compresses to JPEG
    ↓
POST to Backend: /api/v1/frames/receive
    ↓
Backend receives
    ↓
(Optional) Passes to ML Pipeline
```

### 4.2 Violation Flow

```
ML Pipeline (Phase 2)
    ↓
Processes frames
    ↓
Detects violation
    ↓
Generates evidence video (MP4)
    ↓
Uploads to storage (S3 or local)
    ↓
POST to Backend: /api/v1/violations
{
  "violation_id": "VIO_001",
  "violation_type": "overspeeding",
  "severity": "high",
  "evidence_video_url": "s3://bucket/video.mp4",
  "ml_confidence": 0.95,
  ...
}
    ↓
Backend stores in PostgreSQL
    ↓
Available via API: GET /api/v1/violations
```

---

## Step 5: API Integration Points

### 5.1 Frame Reception Endpoint

**Used by:** Edge Device (Phase 1)  
**Method:** POST  
**URL:** `/api/v1/frames/receive`  
**Authentication:** None (or API key in production)

```bash
curl -X POST http://localhost:8000/api/v1/frames/receive \
  -H "Content-Type: application/json" \
  -d '{
    "frame_count": 1234,
    "timestamp": "2024-01-15T10:30:45Z",
    "device_id": "CAM_001",
    "frame_data": "base64_jpeg_data_here..."
  }'

# Response
{
  "status": "received",
  "frame_count": 1234,
  "message": "Frame queued for processing"
}
```

### 5.2 Violation Creation Endpoint

**Used by:** ML Pipeline (Phase 2)  
**Method:** POST  
**URL:** `/api/v1/violations`  
**Authentication:** JWT Bearer token

```bash
# Get token first
TOKEN=$(curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"operator","password":"operator@123"}' \
  | jq -r '.access_token')

# Create violation
curl -X POST http://localhost:8000/api/v1/violations \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "violation_id": "VIO_2024_001",
    "violation_type": "overspeeding",
    "severity": "high",
    "track_id": "TRK_123",
    "vehicle_class": "car",
    "detected_at": "2024-01-15T10:30:45Z",
    "evidence_video_url": "s3://bucket/video.mp4",
    "ml_confidence": 0.95,
    "location_name": "Highway Exit 5",
    "latitude": 40.7128,
    "longitude": -74.0060
  }'

# Response
{
  "id": 123,
  "violation_id": "VIO_2024_001",
  "violation_type": "overspeeding",
  "severity": "high",
  "created_at": "2024-01-15T10:30:45.123Z",
  ...
}
```

### 5.3 Violations List Endpoint

**Used by:** Frontend (Phase 4), Operators  
**Method:** GET  
**URL:** `/api/v1/violations?page=1&page_size=10`  
**Authentication:** JWT Bearer token

```bash
curl -X GET "http://localhost:8000/api/v1/violations?page=1&page_size=10" \
  -H "Authorization: Bearer $TOKEN"

# Response
{
  "total": 150,
  "page": 1,
  "page_size": 10,
  "violations": [
    {
      "id": 1,
      "violation_id": "VIO_2024_001",
      "violation_type": "overspeeding",
      ...
    },
    ...
  ]
}
```

### 5.4 Analytics Dashboard

**Used by:** Frontend (Phase 4), Management  
**Method:** GET  
**URL:** `/api/v1/analytics`  
**Authentication:** JWT Bearer token

```bash
curl -X GET http://localhost:8000/api/v1/analytics \
  -H "Authorization: Bearer $TOKEN"

# Response
{
  "total_violations": 1250,
  "violations_today": 47,
  "violations_this_week": 312,
  "violations_this_month": 1250,
  "high_severity_count": 89,
  "reviewed_count": 1100,
  "fine_issued_count": 850,
  "by_type": [
    {"type": "overspeeding", "count": 750, "percentage": 60},
    {"type": "helmet", "count": 300, "percentage": 24},
    {"type": "signal_jump", "count": 200, "percentage": 16}
  ],
  "daily_stats": [...]
}
```

---

## Step 6: Testing the Complete System

### 6.1 Manual End-to-End Test

```bash
# Terminal 1: Backend
cd backend
python main.py

# Terminal 2: Edge Device
cd edge_device
python edge_capture.py

# Terminal 3: ML Pipeline
cd ml_pipeline
python main_pipeline.py

# Terminal 4: Test API
# Get auth token
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"operator","password":"operator@123"}' \
  | grep -o '"access_token":"[^"]*' | cut -d'"' -f4)

# Check violations created
curl -s -X GET http://localhost:8000/api/v1/violations \
  -H "Authorization: Bearer $TOKEN" | jq '.total'

# Should show: 15+ violations created from the running ML pipeline
```

### 6.2 Verify Each Phase

```bash
# Phase 1: Edge Device
curl http://localhost:8001/health 2>/dev/null && echo "✓ Edge Device" || echo "✗ Edge Device"

# Phase 2: ML Pipeline
ps aux | grep main_pipeline.py | grep -v grep && echo "✓ ML Pipeline" || echo "✗ ML Pipeline"

# Phase 3: Backend
curl http://localhost:8000/api/v1/health 2>/dev/null && echo "✓ Backend" || echo "✗ Backend"

# Database
psql -h localhost -U postgres -d traffic_violations_db -c "SELECT COUNT(*) FROM violation;" 2>/dev/null && echo "✓ Database" || echo "✗ Database"
```

---

## Step 7: Frontend Integration (Phase 4)

### 7.1 Frontend to Backend

The React frontend will consume:

```javascript
// API calls from frontend
const API_URL = 'http://localhost:8000/api/v1';

// Login
POST ${API_URL}/auth/login

// Get violations
GET ${API_URL}/violations

// Get violation detail
GET ${API_URL}/violations/{id}

// Get analytics
GET ${API_URL}/analytics

// Create violation (operators only)
POST ${API_URL}/violations
```

### 7.2 Frontend .env Configuration

```env
REACT_APP_API_URL=http://localhost:8000/api/v1
REACT_APP_API_TIMEOUT=30000
REACT_APP_AUTO_REFRESH_INTERVAL=30000
```

---

## Configuration Reference

### Edge Device Configuration

**File:** `edge_device/.env`

```env
CAMERA_ID=1
BACKEND_URL=http://127.0.0.1:8000
TRANSMISSION_INTERVAL=0.033  # 30 FPS
```

### ML Pipeline Configuration

**File:** `ml_pipeline/.env`

```env
DATABASE_URL=postgresql://postgres:password@localhost:5432/traffic_violations_db
BACKEND_URL=http://127.0.0.1:8000
YOLO_MODEL=yolov8m.pt
SPEED_THRESHOLD_KMH=60
ML_CONFIDENCE=0.5
```

### Backend Configuration

**File:** `backend/.env`

```env
DATABASE_URL=postgresql://postgres:password@localhost:5432/traffic_violations_db
JWT_SECRET_KEY=your-secret-key
STORAGE_TYPE=local
HOST=127.0.0.1
PORT=8000
```

---

## Troubleshooting Integration

### Issue: Backend can't connect to database

```bash
# Check PostgreSQL
docker-compose ps postgres

# Check logs
docker-compose logs postgres

# Restart
docker-compose restart postgres
```

### Issue: Edge device frames not reaching backend

```bash
# Check backend is running
curl http://localhost:8000/api/v1/health

# Check BACKEND_URL in edge_device/.env
grep BACKEND_URL edge_device/.env

# Verify network connectivity
ping localhost
```

### Issue: ML Pipeline not sending violations

```bash
# Check backend API for JWT token
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"operator","password":"operator@123"}'

# Should receive access_token

# Check ML pipeline logs for auth errors
```

### Issue: Violations not appearing in database

```bash
# Check database connection
psql -h localhost -U postgres -d traffic_violations_db

# List violations
SELECT COUNT(*) FROM violation;

# If 0, check backend logs:
# grep -i "violation\|error" backend.log
```

---

## Performance Optimization

### Frame Rate

- **Edge Device:** 30 FPS (configurable)
- **ML Pipeline:** Process ~10-20 FPS (GPU dependent)
- **Backend:** Handle 100+ frames/second

### Database

- Connection pool: 20 connections
- Index on `violation.detected_at`
- Index on `violation.violation_type`
- Query timeout: 30 seconds

### Storage

- Local: Store in `./evidence_videos/`
- S3: Automatic signed URLs (1 hour expiry)

---

## Monitoring the System

### Check All Components

```bash
#!/bin/bash
echo "=== System Health Check ==="

echo -n "Backend API: "
curl -s http://localhost:8000/api/v1/health > /dev/null && echo "✓" || echo "✗"

echo -n "Database: "
psql -h localhost -U postgres -d traffic_violations_db -c "SELECT 1" 2>/dev/null > /dev/null && echo "✓" || echo "✗"

echo -n "Evidence Storage: "
[ -d "./evidence_videos" ] && echo "✓" || echo "✗"

echo -n "Total Violations: "
VIOLATIONS=$(curl -s -H "Authorization: Bearer TOKEN" http://localhost:8000/api/v1/violations | grep -o '"total":[0-9]*' | cut -d':' -f2)
echo "$VIOLATIONS"

echo "=== All Systems Ready ==="
```

---

## Next Steps

1. **Start Infrastructure:** `docker-compose up -d`
2. **Run Backend:** `python main.py` (backend/)
3. **Run Edge Device:** `python edge_capture.py` (edge_device/)
4. **Run ML Pipeline:** `python main_pipeline.py` (ml_pipeline/)
5. **Access Dashboard:** http://localhost:8000/api/docs
6. **Build Frontend:** Create React dashboard (Phase 4)

---

## Summary

| Phase | Component | Status | Endpoint |
|-------|-----------|--------|----------|
| 1 | Edge Device | ✅ Ready | POST /frames/receive |
| 2 | ML Pipeline | ✅ Ready | POST /violations |
| 3 | Backend API | ✅ Ready | GET /violations, /analytics |
| 4 | Frontend | ⏳ Next | Consumes all APIs |

**All phases are now integrated and ready for end-to-end testing!**
