# AI-Powered Smart Traffic Violation Detection Network

## Project Overview
A comprehensive, end-to-end system for detecting and recording traffic violations using AI/ML, edge computing, and cloud infrastructure.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                                                                       │
│  ┌─────────────────┐     ┌─────────────────┐     ┌──────────────┐  │
│  │  Edge Device    │────>│   ML Pipeline   │────>│    Backend   │  │
│  │  (Webcam)       │     │   (ML Models)   │     │   (FastAPI)  │  │
│  └─────────────────┘     └─────────────────┘     └──────────────┘  │
│                                                           │          │
│                                                           │          │
│                                                   ┌───────▼────────┐│
│                                                   │  PostgreSQL DB ││
│                                                   │   + AWS S3     ││
│                                                   └────────────────┘│
│                                                                      │
│  ┌────────────────────────────────────────────────────────────────┐│
│  │   React Web Portal (Frontend)                                   ││
│  │   - Admin Dashboard                                             ││
│  │   - Violation Logs & Analytics                                  ││
│  │   - Video Playback                                              ││
│  └────────────────────────────────────────────────────────────────┘│
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
```

## Tech Stack
- **Edge/IoT**: Python, OpenCV, WebSocket/HTTP
- **ML/AI**: YOLOv8 (Detection), ByteTrack (Tracking)
- **Backend**: FastAPI, SQLAlchemy, PostgreSQL
- **Frontend**: React.js, Tailwind CSS, Axios
- **Security**: JWT, BCrypt, HTTPS/WSS
- **Cloud**: AWS S3 (Boto3)

## Project Structure
```
traffic-violation-system/
├── edge_device/          # Phase 1: Webcam capture & transmission
│   ├── edge_capture.py
│   ├── edge_capture_websocket.py
│   ├── .env
│   └── README.md
│
├── ml_pipeline/          # Phase 2: YOLO detection & tracking
│   ├── detector.py
│   ├── tracker.py
│   ├── violations.py
│   └── README.md
│
├── backend/              # Phase 3 & 4: FastAPI server
│   ├── main.py
│   ├── models.py
│   ├── database.py
│   ├── routes.py
│   ├── auth.py
│   ├── storage.py
│   ├── .env
│   └── README.md
│
├── frontend/             # Phase 5: React dashboard
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── App.jsx
│   │   └── index.jsx
│   ├── package.json
│   └── README.md
│
├── requirements.txt      # Python dependencies
└── README.md            # This file
```

## Phases & Progress

### ✅ Phase 1: IoT & Edge Device (COMPLETED)
- [x] Webcam frame capture (OpenCV)
- [x] JPEG compression
- [x] HTTP POST transmission to backend
- [x] WebSocket alternative for lower latency
- [x] Error handling & recovery
- [x] Performance monitoring

**Files**: `edge_device/edge_capture.py` and `edge_capture_websocket.py`

**How to run**:
```bash
pip install -r requirements.txt
cd edge_device
python edge_capture.py
```

### ✅ Phase 2: Deep Learning Pipeline (COMPLETED)
- [x] YOLO vehicle/rider detection (detector.py)
- [x] ByteTrack for object tracking (tracker.py)
- [x] Overspeeding violation logic (ROI-based speed calculation)
- [x] Helmet detection classifier (placeholder + extensible)
- [x] Signal jumping detection (stop-line based)
- [x] Video clip generation for violations (3s before + after)
- [x] Frame buffering for evidence collection
- [x] ML Pipeline orchestrator (main_pipeline.py)

### ⏳ Phase 3: Backend & Cloud Storage (NOT STARTED)
- [ ] FastAPI server setup
- [ ] PostgreSQL schema (Users, Violations)
- [ ] Frame reception endpoint
- [ ] AWS S3 integration (or local mock)
- [ ] RESTful API endpoints

### ⏳ Phase 4: Web Portal & Dashboard (NOT STARTED)
- [ ] React app initialization
- [ ] Login page with JWT auth
- [ ] Admin dashboard with analytics
- [ ] Violation logs table
- [ ] Video playback modal
- [ ] Live feed placeholder

### ⏳ Phase 5: Security Implementation (NOT STARTED)
- [ ] JWT token generation & validation
- [ ] Password hashing (bcrypt)
- [ ] Protected API routes
- [ ] Axios request interceptor for JWT
- [ ] HTTPS/WSS setup

## Installation & Setup

### Prerequisites
- Python 3.8+
- Node.js 16+
- PostgreSQL 12+
- Webcam or USB camera

### Quick Start
```bash
# Install Python dependencies
pip install -r requirements.txt

# Install frontend dependencies (later phases)
cd frontend
npm install
```

## Environment Variables

### Backend (.env in backend/)
```
DATABASE_URL=postgresql://user:password@localhost:5432/traffic_db
JWT_SECRET_KEY=your-secret-key-here
AWS_ACCESS_KEY_ID=your-aws-key
AWS_SECRET_ACCESS_KEY=your-aws-secret
AWS_S3_BUCKET=traffic-violations
```

### Edge Device (.env in edge_device/)
```
CAMERA_ID=0
FRAME_WIDTH=1280
FRAME_HEIGHT=720
FPS=30
JPEG_QUALITY=80
BACKEND_URL=http://localhost:8000/receive_frames
```

## Features by Phase

### Phase 1: Edge Device
- ✅ Multi-threaded frame capture
- ✅ Configurable compression & quality
- ✅ HTTP/WebSocket transmission
- ✅ Network error handling
- ✅ Performance statistics

### Phase 2: ML Pipeline
- 🔄 Vehicle detection (cars, trucks, buses, motorcycles)
- 🔄 Person detection (riders)
- 🔄 Multi-object tracking with unique IDs
- 🔄 Speed estimation from video frames
- 🔄 Helmet detection classification
- 🔄 Signal state detection

### Phase 3: Backend
- 🔄 REST API for frame reception
- 🔄 Database storage for violations
- 🔄 Cloud storage for video evidence
- 🔄 Analytics endpoints
- 🔄 User management

### Phase 4: Frontend
- 🔄 Secure login
- 🔄 Violation analytics dashboard
- 🔄 Searchable violation logs
- 🔄 Video evidence viewer
- 🔄 Real-time statistics

### Phase 5: Security
- 🔄 JWT-based authentication
- 🔄 Password hashing & validation
- 🔄 HTTPS enforcement
- 🔄 Secure token refresh

## API Endpoints (Phase 3+)

```
POST   /receive_frames          # ML pipeline receives video frames
POST   /violations              # Create violation record
GET    /violations              # List all violations (authenticated)
GET    /violations/{id}         # Get violation details + video URL
GET    /analytics               # Dashboard analytics data
POST   /auth/login              # Admin login
POST   /auth/logout             # Logout
POST   /auth/refresh            # Refresh JWT token
```

## Violation Types

### 1. Overspeeding
- **Detection Method**: ROI-based speed calculation
- **Parameters**: Define virtual "speed gate" lines, measure pixels traveled, convert to m/s
- **Evidence**: 3-second clip before + 3-second after

### 2. Helmet Violation
- **Detection Method**: Secondary classifier on cropped rider regions
- **Parameters**: Motorcycle + person overlap threshold
- **Evidence**: Clip showing rider without helmet

### 3. Signal Jumping
- **Detection Method**: Vehicle crossing "stop line" during RED signal
- **Parameters**: Stop line coordinates, signal state variable
- **Evidence**: Clip showing vehicle crossing when signal = RED

## Performance Metrics

- **Edge Device**: 30 FPS capture, 80% JPEG quality, ~500KB/s upload bandwidth
- **ML Pipeline**: YOLO inference ~50ms per frame (GPU), tracking ~10ms
- **Backend**: Target <100ms latency per request
- **Database**: PostgreSQL indexed queries <50ms

## Security Considerations

1. **Authentication**: JWT tokens with 30-minute expiration
2. **Authorization**: Role-based access (admin, operator, viewer)
3. **Data Protection**: HTTPS/WSS encryption in transit
4. **Database**: Encrypted passwords, SQL injection prevention (SQLAlchemy)
5. **Storage**: S3 bucket policies, signed URLs for video access

## Troubleshooting

### Camera Not Found
```bash
# Check connected devices
python -c "import cv2; print(cv2.__version__)"
# Test camera
python -c "import cv2; cap = cv2.VideoCapture(0); print(cap.isOpened())"
```

### Backend Connection Failed
```
Check: BACKEND_URL in .env
       Backend server is running on specified port
       Firewall is not blocking connections
```

### Database Connection Error
```
Check: DATABASE_URL is correct
       PostgreSQL service is running
       User credentials are valid
```

## Deployment

### Local Development
```bash
# Terminal 1: Run edge device
cd edge_device && python edge_capture.py

# Terminal 2: Run backend server
cd backend && python main.py

# Terminal 3: Run frontend dev server
cd frontend && npm start
```

### Production (Docker)
```bash
docker-compose up -d
```

## Contributing
- Follow PEP 8 for Python code
- ES6+ for JavaScript
- Add comments for complex logic
- Test before submitting

## License
MIT License - See LICENSE file

## Support & Documentation
- Phase 1 README: [edge_device/README.md](edge_device/README.md)
- Phase 2 README: [ml_pipeline/README.md](ml_pipeline/README.md)
- Phase 3 README: [backend/README.md](backend/README.md) (coming soon)
- Phase 4 README: [frontend/README.md](frontend/README.md) (coming soon)

---

**Status**: Phase 1 ✅ | Phase 2 ✅ | Next: Phase 3 (Backend & Database)
