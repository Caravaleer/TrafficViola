# Phase 2: Deep Learning Pipeline

## Overview
Complete ML pipeline for detecting vehicles, tracking them across frames, and identifying traffic violations.

## Architecture

```
Frame Input
   ↓
[YOLO Detection] - Detect vehicles, persons
   ↓
[ByteTracker] - Assign unique IDs, track across frames
   ↓
[Violation Detector] - Analyze tracks for violations
   ├── Speed Calculator - Detect overspeeding
   ├── Helmet Detector - Detect helmet violations
   └── Signal Detector - Detect signal jumping
   ↓
[Frame Buffer] - Store recent frames
   ↓
[Video Generator] - Create 3s before + 3s after evidence clip
   ↓
Violation Event + Evidence Video
```

## Components

### 1. **detector.py** - YOLO Vehicle Detection
Vehicle and person detection using YOLOv8 models.

**Features:**
- Models: YOLOv8n (nano), s (small), m (medium), l (large)
- Classes: car, motorcycle, bus, truck, person
- GPU/CPU support
- Configurable confidence threshold
- Visualization with bounding boxes

**Usage:**
```python
from detector import VehicleDetector
import cv2

detector = VehicleDetector(model_name='yolov8m.pt', confidence_threshold=0.5)
cap = cv2.VideoCapture(0)

ret, frame = cap.read()
detections = detector.detect(frame)
frame_viz = detector.visualize_detections(frame, detections)
```

**Output:**
```python
{
    'boxes': [
        {
            'bbox': [x1, y1, x2, y2],      # Bounding box coordinates
            'confidence': 0.92,             # Detection confidence
            'class_id': 2,                  # COCO class ID
            'class_name': 'car',            # Class name
            'width': 150,                   # Box width in pixels
            'height': 100,                  # Box height in pixels
            'center': [125, 90]             # Center coordinates
        }
    ],
    'vehicles': [...],                      # Filtered vehicle detections
    'persons': [...],                       # Person detections
    'inference_time': 45.2                  # Inference time in ms
}
```

### 2. **tracker.py** - Multi-Object Tracking
ByteTrack-inspired centroid-based tracking system.

**Features:**
- Unique ID assignment for each object
- Centroid-distance matching
- Track history with spatial trajectory
- Velocity estimation
- Position prediction
- Track lifecycle management (new, active, lost)

**Usage:**
```python
from tracker import ByteTracker

tracker = ByteTracker(
    max_age=30,                      # Max frames to keep inactive track
    track_distance_threshold=50      # Max matching distance in pixels
)

# In loop:
tracked_result = tracker.update(detections)

# tracked_result['tracked_objects'] = Dict[track_id, Track]
# Each Track has:
#   - track_id, class_name, state
#   - history: List of detections across frames
#   - pixels_traveled: Total distance traveled
#   - get_velocity(): Returns (dx, dy) velocity
#   - predict_position(): Predict future position
```

**Output:**
```python
{
    'tracked_objects': {
        1: Track(track_id=1, class_name='car', state='active', ...),
        2: Track(track_id=2, class_name='motorcycle', state='active', ...),
        ...
    },
    'frame_id': 150,
    'total_active_tracks': 5,
    'total_tracks': 8
}
```

### 3. **violations.py** - Violation Detection
Detects three types of traffic violations:

#### 3.1 Overspeeding Detection
- **Method**: ROI-based speed calculation
- **Process**:
  1. Define Region of Interest (ROI) with known pixel-to-meter ratio
  2. Track when vehicle crosses ROI entry and exit
  3. Calculate time to cross ROI
  4. Convert pixels to meters, calculate m/s, convert to km/h
  5. Compare against speed threshold

```python
speed_calculator = SpeedCalculator(
    roi_start_y=200,           # Top of ROI
    roi_end_y=400,             # Bottom of ROI
    pixels_per_meter=10.0,     # Calibration (10 pixels = 1 meter)
    fps=30.0
)

speed_kmh, crossed = speed_calculator.calculate_speed_kmh(track_history)
```

#### 3.2 Helmet Detection
- **Method**: Image analysis on rider head region
- **Process**:
  1. Detect motorcycle and person overlap
  2. Crop upper 40% of rider bbox (approximate head location)
  3. Compute edge density in that region
  4. High edge density → helmet present
  5. Production: Use trained helmet classifier

```python
helmet_detector = HelmetDetector(confidence_threshold=0.7)
helmet_found, confidence = helmet_detector.detect_helmet(
    frame,
    rider_bbox=[x1, y1, x2, y2],
    rider_center=[cx, cy]
)
```

#### 3.3 Signal Jumping Detection
- **Method**: Stop-line crossing with signal state
- **Process**:
  1. Define stop-line Y-coordinate
  2. Check if vehicle crosses stop line in track history
  3. Check current signal state
  4. If crosses during RED → violation

```python
signal_detector = SignalJumpDetector(stop_line_y=300)
violation, reason = signal_detector.has_crossed_stop_line(
    track_history,
    signal_state='RED'
)
```

**Violation Output:**
```python
ViolationEvent(
    violation_id='SPEED_0_1650123456000',
    violation_type='overspeeding',        # 'overspeeding', 'helmet', 'signal_jump'
    track_id=1,
    vehicle_class='car',
    timestamp='2026-04-15T10:30:45.123456',
    metadata={
        'detected_speed_kmh': 75.5,
        'speed_limit_kmh': 60.0,
        'excess_speed_kmh': 15.5
    },
    severity='high'                        # 'low', 'medium', 'high'
)
```

### 4. **video_generator.py** - Evidence Video Generation

#### FrameBuffer
Circular buffer storing recent frames for evidence generation.

```python
frame_buffer = FrameBuffer(
    max_frames=300,    # 10 seconds at 30 FPS
    fps=30
)

# Add frames continuously
for frame, frame_id in stream:
    frame_buffer.add_frame(frame, frame_id)

# When violation detected, get surrounding frames
evidence_frames = frame_buffer.get_frames_around(
    frame_id=150,
    before_frames=90,  # 3 seconds before
    after_frames=90    # 3 seconds after
)
```

#### VideoClipGenerator
Generate MP4 video clips with violation metadata overlay.

```python
video_gen = VideoClipGenerator(
    output_dir='./evidence_videos',
    codec='mp4v',      # 'mp4v', 'avc1', 'mjpg'
    fps=30,
    quality=80
)

clip_path = video_gen.generate_clip(
    evidence_frames,
    violation_id='SPEED_0_123456789',
    violation_type='overspeeding',
    draw_metadata=True
)
```

### 5. **main_pipeline.py** - Orchestrator

Coordinates all components in a unified pipeline.

```python
from main_pipeline import MLPipeline

pipeline = MLPipeline(
    model_name='yolov8m.pt',
    speed_threshold_kmh=60,
    output_dir='./evidence_videos'
)

# Process frame
result = pipeline.process_frame(frame, signal_state='GREEN')

# result contains:
# - detections: Count and timing info
# - tracks: Active and total track count
# - violations: List of detected violations
# - evidence_clips: Paths to generated video files
```

## Configuration Parameters

### Detection
- **model_name**: YOLO variant ('yolov8n.pt', 'yolov8s.pt', 'yolov8m.pt', 'yolov8l.pt')
- **confidence_threshold**: 0.4-0.6 (lower = more detections, more false positives)

### Tracking
- **max_age**: 20-50 frames (how long to keep inactive tracks)
- **track_distance_threshold**: 30-100 pixels (max distance for matching detections)

### Speed Detection
- **speed_threshold_kmh**: Speed limit (typically 40-80 km/h for traffic enforcement)
- **pixels_per_meter**: Calibration value (depends on camera angle/height)
  - Measure a known distance in pixels and calculate ratio
  - Example: 50-pixel car = 5 meters → pixels_per_meter = 10

### ROI Definition
- **roi_start_y, roi_end_y**: Define speed measurement region
  - Typical: y1=200, y2=400 (for 720p video starting at top)

### Stop Line
- **stop_line_y**: Y-coordinate of stop/signal line
- **stop_line_margin**: Tolerance in pixels (±10px default)

## Performance Metrics

### Typical Inference Times (fps=30)
- YOLOv8n (GPU): ~15 ms → ~67 FPS
- YOLOv8s (GPU): ~25 ms → ~40 FPS
- YOLOv8m (GPU): ~45 ms → ~22 FPS
- YOLOv8n (CPU): ~100 ms → ~10 FPS

### Tracking Overhead
- ByteTracker: ~5-10 ms per frame

### Overall Pipeline
- Edge to Violation Detection: ~50-100 ms latency
- Video Generation: ~500-1000 ms for 6-second clip

## Testing

### Test Detector Only
```bash
python detector.py
```
Press 'q' to exit

### Test Detector + Tracker
```bash
python tracker.py
```
See real-time tracking with trails

### Test Full Pipeline
```bash
python main_pipeline.py
```
- Press 'q' to quit
- Press 'r' to toggle signal state (RED/GREEN) for testing signal jumping
- Logs show violations detected

## Troubleshooting

### CUDA Out of Memory
```python
# Use smaller model
detector = VehicleDetector(model_name='yolov8n.pt')
```

### Slow Inference
```python
# Use CPU instead of GPU (sometimes faster for small batches)
detector = VehicleDetector(device='cpu')
```

### No Detections
- Lower confidence threshold: `confidence_threshold=0.3`
- Check camera resolution and lighting
- Verify YOLO model downloaded correctly

### Unrealistic Speed Calculations
- Recalibrate `pixels_per_meter`
- Adjust ROI width/height
- Check FPS setting matches actual video FPS

## Integration with Backend

The ML Pipeline will be integrated into the backend API in Phase 3:

```python
# Backend receives frame from edge device
frame = decode_base64_frame(request.frame_data)

# Process through ML pipeline
result = ml_pipeline.process_frame(frame, signal_state='GREEN')

# Store violations in database
for violation in result['violations']:
    store_violation_in_db(violation)
    
# Return results to edge device
return {'status': 'processed', 'violations': result['violations']}
```

## Next Steps

- **Phase 3**: Integrate ML pipeline with FastAPI backend
- **Phase 4**: Display violation logs and videos in React dashboard
- **Phase 5**: Add security (JWT authentication)

## Best Practices

1. **Calibrate carefully**: Measure known distances to get accurate `pixels_per_meter`
2. **Adjust ROI independently**: Different lanes may need different ROI positions
3. **Template-specific settings**: Different roads/cameras may need parameter tuning
4. **Monitor false positives**: Adjust thresholds based on real-world testing
5. **Regular retraining**: Collect false positive cases for model retraining

## References

- YOLOv8: https://docs.ultralytics.com/
- ByteTrack: https://github.com/ifzhang/ByteTrack
- OpenCV: https://docs.opencv.org/
