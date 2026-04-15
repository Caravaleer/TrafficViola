"""
ML Pipeline Orchestrator - Phase 2
Purpose: Orchestrate detection, tracking, and violation logic.

This module coordinates the entire ML pipeline:
1. Receives frames from edge device
2. Runs YOLO detection
3. Tracks objects across frames
4. Detects violations
5. Generates evidence video clips
"""

import logging
from typing import Dict, List
from datetime import datetime, timezone
from collections import defaultdict
import json

from detector import VehicleDetector
from tracker import ByteTracker
from violations import ViolationDetector, SpeedCalculator, HelmetDetector, SignalJumpDetector
from video_generator import FrameBuffer, VideoClipGenerator

logger = logging.getLogger(__name__)


class MLPipeline:
    """
    Main ML pipeline coordinating all components.
    """
    
    def __init__(self,
                 model_name: str = 'yolov8m.pt',
                 confidence_threshold: float = 0.5,
                 speed_threshold_kmh: float = 60,
                 output_dir: str = './evidence_videos',
                 max_track_age: int = 30):
        """
        Initialize ML pipeline.
        
        Args:
            model_name: YOLO model to use
            confidence_threshold: Detection confidence threshold
            speed_threshold_kmh: Speed limit for violation detection
            output_dir: Output directory for evidence videos
            max_track_age: Max frames to keep inactive track
        """
        logger.info("Initializing ML Pipeline...")
        
        # Initialize components
        self.detector = VehicleDetector(
            model_name=model_name,
            confidence_threshold=confidence_threshold
        )
        
        self.tracker = ByteTracker(
            max_age=max_track_age,
            track_distance_threshold=50
        )
        
        self.speed_calculator = SpeedCalculator(
            roi_start_y=200,
            roi_end_y=400,
            roi_width=640,
            pixels_per_meter=10.0,
            fps=30.0
        )
        
        self.helmet_detector = HelmetDetector()
        
        self.signal_detector = SignalJumpDetector(
            stop_line_y=300,
            stop_line_margin=10
        )
        
        self.violation_detector = ViolationDetector(
            speed_threshold_kmh=speed_threshold_kmh,
            speed_calculator=self.speed_calculator,
            helmet_detector=self.helmet_detector,
            signal_detector=self.signal_detector
        )
        
        self.frame_buffer = FrameBuffer(max_frames=300)  # 10 seconds at 30 FPS
        
        self.video_generator = VideoClipGenerator(
            output_dir=output_dir,
            codec='mp4v',
            fps=30
        )
        
        # Statistics
        self.frame_count = 0
        self.violations_detected = []
        self.violations_by_type = defaultdict(int)
        
        logger.info("ML Pipeline initialized successfully")
    
    def process_frame(self,
                     frame,
                     signal_state: str = 'GREEN') -> Dict:
        """
        Process a single frame through the entire pipeline.
        
        Args:
            frame: Input video frame
            signal_state: Current traffic signal state ('RED', 'YELLOW', 'GREEN')
            
        Returns:
            dict: Processing results including detections, tracks, violations
        """
        self.frame_count += 1
        
        # Step 1: Detection
        detections = self.detector.detect(frame)
        
        # Step 2: Tracking
        tracked_result = self.tracker.update(detections)
        
        # Step 3: Buffer frame
        self.frame_buffer.add_frame(frame, self.frame_count)
        
        # Step 4: Violation Detection
        violations = self.violation_detector.process_frame(
            frame,
            tracked_result['tracked_objects'],
            signal_state
        )
        
        # Step 5: Generate evidence videos for violations
        evidence_clips = []
        for violation in violations:
            evidence_frames = self.frame_buffer.get_frames_around(
                self.frame_count,
                before_frames=90,   # 3 seconds before
                after_frames=90     # 3 seconds after
            )
            
            if evidence_frames:
                clip_path = self.video_generator.generate_clip(
                    evidence_frames,
                    violation.violation_id,
                    violation.violation_type
                )
                
                if clip_path:
                    violation.metadata['video_clip'] = clip_path
                    evidence_clips.append(clip_path)
            
            # Track statistics
            self.violations_detected.append(violation)
            self.violations_by_type[violation.violation_type] += 1
        
        # Prepare result
        result = {
            'frame_id': self.frame_count,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'detections': {
                'total': len(detections['boxes']),
                'vehicles': len(detections['vehicles']),
                'persons': len(detections['persons']),
                'inference_time_ms': detections['inference_time']
            },
            'tracks': {
                'active': tracked_result['total_active_tracks'],
                'total': tracked_result['total_tracks']
            },
            'violations': [v.to_dict() for v in violations],
            'evidence_clips': evidence_clips,
            'signal_state': signal_state
        }
        
        return result
    
    def get_statistics(self) -> Dict:
        """Get pipeline statistics."""
        return {
            'frames_processed': self.frame_count,
            'total_violations': len(self.violations_detected),
            'violations_by_type': dict(self.violations_by_type),
            'detector_stats': self.detector.get_statistics(),
            'tracker_stats': self.tracker.get_statistics()
        }
    
    def get_violations(self, limit: int = None) -> List[Dict]:
        """Get recent violations."""
        violations = [v.to_dict() for v in self.violations_detected]
        if limit:
            return violations[-limit:]
        return violations


def main():
    """Test the ML pipeline."""
    import cv2
    import time
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - [%(levelname)s] - %(message)s'
    )
    
    # Initialize pipeline
    pipeline = MLPipeline(
        model_name='yolov8n.pt',
        confidence_threshold=0.5,
        speed_threshold_kmh=60
    )
    
    # Open webcam
    cap = cv2.VideoCapture(1)
    if not cap.isOpened():
        logger.error("Cannot open camera")
        return
    
    logger.info("Starting ML Pipeline.")
    logger.info("Press 'q' to exit, 'r' to toggle RED signal state")
    
    signal_state = 'GREEN'
    signal_toggle_time = time.time()
    
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            # Toggle signal state every 5 seconds for testing
            if time.time() - signal_toggle_time > 5:
                signal_state = 'RED' if signal_state == 'GREEN' else 'GREEN'
                signal_toggle_time = time.time()
                logger.info(f"Signal toggled to: {signal_state}")
            
            # Process frame
            result = pipeline.process_frame(frame, signal_state)
            
            # Visualize
            frame_vis = pipeline.detector.visualize_detections(
                frame,
                pipeline.detector.detect(frame)
            )
            
            # Add stats overlay
            stats_text = (
                f"Frame: {result['frame_id']} | "
                f"Detections: {result['detections']['total']} | "
                f"Signal: {signal_state} | "
                f"Violations: {len(result['violations'])}"
            )
            cv2.putText(frame_vis, stats_text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX,
                       0.7, (0, 255, 0), 2)
            
            # Show violations if any
            if result['violations']:
                for i, violation in enumerate(result['violations']):
                    vtext = f"❌ {violation['violation_type'].upper()}: " \
                           f"{violation['metadata']}"
                    cv2.putText(frame_vis, vtext, (10, 60 + i * 30),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
            
            cv2.imshow('ML Pipeline', frame_vis)
            
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            elif key == ord('r'):
                signal_state = 'RED' if signal_state == 'GREEN' else 'GREEN'
                signal_toggle_time = time.time()
                logger.info(f"Manual signal toggle to: {signal_state}")
            
            # Log every 100 frames
            if result['frame_id'] % 100 == 0:
                logger.info(f"Frame {result['frame_id']} | "
                           f"Detections: {result['detections']['total']} | "
                           f"Violations so far: {len(pipeline.violations_detected)}")
    
    finally:
        cap.release()
        cv2.destroyAllWindows()
        
        stats = pipeline.get_statistics()
        logger.info(f"Pipeline Statistics: {json.dumps(stats, indent=2)}")


if __name__ == "__main__":
    main()
