# Phase 1: IoT & Edge Device Capture Module

## Overview
This module captures video frames from the laptop's built-in or connected webcam and transmits them to the backend server for processing.

## Features
✅ Continuous frame capture from webcam at configurable frame rate  
✅ JPEG compression for efficient transmission (configurable quality)  
✅ HTTP POST transmission to backend server  
✅ Robust error handling (camera disconnect, network failures)  
✅ Performance monitoring (frame count, dropped frames, transmission errors)  
✅ Multithreaded architecture (capture runs in background)  
✅ Configurable parameters via environment variables  
✅ Comprehensive logging to file and console  

## Components
- **edge_capture.py**: Main module with `EdgeDeviceCapture` class
  - `initialize_camera()`: Initialize webcam capture
  - `capture_frame()`: Read frame from camera
  - `compress_frame()`: JPEG compression
  - `transmit_frame()`: HTTP POST to backend
  - `capture_and_stream_loop()`: Main capture loop with threading

## Configuration
Edit `.env` or set environment variables:
```
CAMERA_ID=0              # Webcam device ID (0 = default)
FRAME_WIDTH=1280         # Frame width in pixels
FRAME_HEIGHT=720         # Frame height in pixels
FPS=30                   # Target frames per second
JPEG_QUALITY=80          # JPEG compression quality (1-100)
BACKEND_URL=http://localhost:8000/receive_frames  # Backend endpoint
```

## Usage

### Prerequisites
```bash
pip install -r ../requirements.txt
```

### Run the Edge Capture Module
```bash
python edge_capture.py
```

### Expected Output
```
2026-04-15 10:30:45,123 - [INFO] - EdgeDeviceCapture initialized: 1280x720 @ 30 FPS
2026-04-15 10:30:45,125 - [INFO] - Backend URL: http://localhost:8000/receive_frames
2026-04-15 10:30:45,126 - [INFO] - Camera ID: 0
2026-04-15 10:30:45,234 - [INFO] - Camera initialized successfully
2026-04-15 10:30:45,235 - [INFO] - Starting capture and stream loop...
2026-04-15 10:30:55,456 - [INFO] - Processed 300 frames | Dropped: 0 | Transmission Errors: 0
...
```

### Stop
Press `Ctrl+C` to gracefully shut down and see final statistics.

## Frame Transmission Format
Each frame is transmitted as JSON via HTTP POST:

```json
{
  "timestamp": "2026-04-15T10:30:45.123456",
  "frame_count": 150,
  "frame_data": "base64_encoded_jpeg_data",
  "frame_width": 1280,
  "frame_height": 720,
  "jpeg_quality": 80
}
```

## Error Handling
- **Camera not found**: Logs error and exits gracefully
- **Network timeout**: Logs warning, increments transmission error count, continues
- **Connection refused**: Handles gracefully, retries with next frame
- **Frame read failure**: Increments dropped frame counter, continues
- **Keyboard interrupt**: Performs cleanup and displays statistics

## Performance Considerations
- Frame rate is controlled via `frame_interval` calculation
- JPEG quality setting trades off bandwidth vs. visual fidelity
- Buffer size set to 1 to minimize latency
- Capture runs in background thread to prevent blocking

## Logging
- Logs written to: `edge_capture.log`
- Console output simultaneously for monitoring
- Statistics logged every 300 frames (~10 seconds at 30 FPS)

## Testing Without Webcam
For testing purposes, you can modify the code to use a video file instead:
```python
# Change in edge_capture.py
self.cap = cv2.VideoCapture('path/to/video.mp4')  # Instead of camera_id
```

## Next Steps
- Phase 2: Deep Learning Pipeline (YOLO detection, tracking, violation logic)
- Phase 3: Backend API to receive and process frames
