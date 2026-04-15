"""
Traffic Violation Detection Module - Phase 2
Purpose: Detect traffic violations (overspeeding, helmet, signal jumping).

Features:
- Overspeeding detection via ROI and speed calculation
- Helmet detection using secondary classifier (placeholder)
- Signal jumping detection (stop line crossing with RED signal)
- Violation event generation with evidence frames
"""

import numpy as np
import cv2
from typing import Dict, List, Tuple
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


@dataclass
class ViolationEvent:
    """Represents a detected traffic violation."""
    
    violation_id: str
    violation_type: str  # 'overspeeding', 'helmet', 'signal_jump'
    track_id: int
    vehicle_class: str
    timestamp: str
    location: Dict = field(default_factory=dict)  # {'roi': [...], 'stop_line': [...]}
    evidence_frames: List[np.ndarray] = field(default_factory=list)
    metadata: Dict = field(default_factory=dict)  # speed, signal_state, etc.
    severity: str = 'medium'  # 'low', 'medium', 'high'
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for storage/transmission."""
        return {
            'violation_id': self.violation_id,
            'violation_type': self.violation_type,
            'track_id': self.track_id,
            'vehicle_class': self.vehicle_class,
            'timestamp': self.timestamp,
            'location': self.location,
            'metadata': self.metadata,
            'severity': self.severity,
            'frame_count': len(self.evidence_frames)
        }


class SpeedCalculator:
    """Calculate vehicle speed from frame sequences."""
    
    def __init__(self,
                 roi_start_y: int,
                 roi_end_y: int,
                 roi_width: int,
                 pixels_per_meter: float = 10.0,
                 fps: float = 30.0):
        """
        Initialize speed calculator.
        
        Args:
            roi_start_y: Top Y coordinate of ROI
            roi_end_y: Bottom Y coordinate of ROI
            roi_width: Width of ROI
            pixels_per_meter: Calibration factor (pixels equivalent to 1 meter)
            fps: Frames per second of video
        """
        self.roi_start_y = roi_start_y
        self.roi_end_y = roi_end_y
        self.roi_width = roi_width
        self.pixels_per_meter = pixels_per_meter
        self.fps = fps
        
        self.roi_height = roi_end_y - roi_start_y
        logger.info(f"SpeedCalculator initialized: ROI height={self.roi_height}px, "
                   f"Calibration: {pixels_per_meter}px/m, FPS: {fps}")
    
    def calculate_speed(self, track_history: List[Dict]) -> Tuple[float, bool]:
        """
        Calculate average speed of a vehicle from track history.
        
        Args:
            track_history: List of detections with frame_id and center
            
        Returns:
            tuple: (speed_mps, crossed_roi) where speed_mps is m/s, crossed_roi is bool
        """
        if len(track_history) < 2:
            return 0.0, False
        
        # Check if track crossed the ROI region
        entry_is_before_roi = None
        exit_is_after_roi = None
        entry_frame = None
        exit_frame = None
        
        for detection in track_history:
            y = detection['center'][1]
            
            if y < self.roi_start_y and entry_is_before_roi is None:
                entry_is_before_roi = True
                entry_frame = detection['frame_id']
            elif y >= self.roi_start_y and entry_is_before_roi and entry_frame is not None:
                # Vehicle entered ROI
                exit_frame = detection['frame_id']
                break
        
        # If vehicle didn't fully cross ROI, try a simpler approach
        crossed_roi = False
        if entry_frame is not None and exit_frame is not None:
            time_to_cross = (exit_frame - entry_frame) / self.fps  # seconds
            distance_pixels = self.roi_height
            distance_meters = distance_pixels / self.pixels_per_meter
            
            if time_to_cross > 0:
                speed_mps = distance_meters / time_to_cross
                crossed_roi = True
                return speed_mps, crossed_roi
        
        # Fallback: calculate speed from overall trajectory
        first = track_history[0]
        last = track_history[-1]
        
        distance_pixels = np.sqrt(
            (last['center'][0] - first['center'][0]) ** 2 +
            (last['center'][1] - first['center'][1]) ** 2
        )
        distance_meters = distance_pixels / self.pixels_per_meter
        
        time_diff = (last['frame_id'] - first['frame_id']) / self.fps
        if time_diff > 0:
            speed_mps = distance_meters / time_diff
        else:
            speed_mps = 0.0
        
        return speed_mps, crossed_roi
    
    def calculate_speed_kmh(self, track_history: List[Dict]) -> Tuple[float, bool]:
        """Calculate speed in km/h."""
        speed_mps, crossed = self.calculate_speed(track_history)
        speed_kmh = speed_mps * 3.6
        return speed_kmh, crossed


class HelmetDetector:
    """Detect helmet usage on motorcyclists."""
    
    def __init__(self, confidence_threshold=0.7):
        """
        Initialize helmet detector.
        
        Note: In production, this would load a trained helmet detection model.
        For now, we use a placeholder heuristic.
        """
        self.confidence_threshold = confidence_threshold
        logger.info("HelmetDetector initialized (placeholder - production would use trained model)")
    
    def detect_helmet(self, 
                     frame: np.ndarray,
                     rider_bbox: List[int],
                     rider_center: List[int]) -> Tuple[bool, float]:
        """
        Detect if rider is wearing a helmet.
        
        Args:
            frame: Video frame
            rider_bbox: [x1, y1, x2, y2] bounding box of rider
            rider_center: [x, y] center of rider detection
            
        Returns:
            tuple: (helmet_detected: bool, confidence: float)
        """
        # Placeholder logic: Check upper portion of rider bbox for bright pixels (helmet)
        x1, y1, x2, y2 = rider_bbox
        
        # Extract head region (top 40% of rider bbox)
        head_height = (y2 - y1) * 0.4
        head_region = frame[int(y1):int(y1 + head_height), x1:x2]
        
        if head_region.size == 0:
            return False, 0.0
        
        # Simple heuristic: check brightness and edge density
        # A helmet typically has distinct edges and brightness variations
        gray = cv2.cvtColor(head_region, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 100, 200)
        edge_density = np.sum(edges > 0) / edges.size
        
        # In production, use a real model
        # For now, use heuristic threshold
        helmet_confidence = edge_density
        helmet_detected = edge_density > 0.2
        
        return helmet_detected, helmet_confidence


class SignalJumpDetector:
    """Detect vehicles crossing stop line during RED signal."""
    
    def __init__(self,
                 stop_line_y: int,
                 stop_line_margin: int = 10):
        """
        Initialize signal jump detector.
        
        Args:
            stop_line_y: Y-coordinate of stop line
            stop_line_margin: Pixel margin for stop line region
        """
        self.stop_line_y = stop_line_y
        self.stop_line_margin = stop_line_margin
        logger.info(f"SignalJumpDetector initialized: stop_line_y={stop_line_y}")
    
    def has_crossed_stop_line(self,
                             track_history: List[Dict],
                             signal_state: str) -> Tuple[bool, str]:
        """
        Check if vehicle crossed stop line during RED signal.
        
        Args:
            track_history: Track detection history
            signal_state: Current signal state ('RED', 'YELLOW', 'GREEN')
            
        Returns:
            tuple: (violation_detected: bool, reason: str)
        """
        if not track_history or len(track_history) < 2:
            return False, ""
        
        # Check if track crosses stop line
        line_min = self.stop_line_y - self.stop_line_margin
        line_max = self.stop_line_y + self.stop_line_margin
        
        crosses_line = False
        crossing_frame = None
        
        for i in range(len(track_history) - 1):
            y1 = track_history[i]['center'][1]
            y2 = track_history[i + 1]['center'][1]
            
            # Check if vehicle crosses from before line to after line
            if (y1 < line_min and y2 >= line_max) or (y1 > line_max and y2 <= line_min):
                crosses_line = True
                crossing_frame = track_history[i + 1]['frame_id']
                break
        
        # If crosses during RED signal, it's a violation
        violation = False
        reason = ""
        
        if crosses_line and signal_state == 'RED':
            violation = True
            reason = f"Signal Jump: Crossed stop line during RED signal at frame {crossing_frame}"
        elif crosses_line:
            reason = f"Stop line crossed during {signal_state} signal at frame {crossing_frame}"
        
        return violation, reason


class ViolationDetector:
    """Main violation detection orchestrator."""
    
    def __init__(self,
                 speed_threshold_kmh=60,
                 speed_calculator=None,
                 helmet_detector=None,
                 signal_detector=None):
        """
        Initialize violation detector.
        
        Args:
            speed_threshold_kmh: Speed limit for overspeeding detection
            speed_calculator: SpeedCalculator instance
            helmet_detector: HelmetDetector instance
            signal_detector: SignalJumpDetector instance
        """
        self.speed_threshold_kmh = speed_threshold_kmh
        
        # Initialize sub-detectors with defaults if not provided
        self.speed_calculator = speed_calculator or SpeedCalculator(
            roi_start_y=200,
            roi_end_y=400,
            roi_width=640,
            pixels_per_meter=10.0,
            fps=30.0
        )
        
        self.helmet_detector = helmet_detector or HelmetDetector()
        
        self.signal_detector = signal_detector or SignalJumpDetector(
            stop_line_y=300
        )
        
        self.violation_counter = 0
        logger.info(f"ViolationDetector initialized: speed_threshold={speed_threshold_kmh} km/h")
    
    def check_overspeeding(self,
                          track_id: int,
                          vehicle_class: str,
                          track_history: List[Dict],
                          frame: np.ndarray) -> List[ViolationEvent]:
        """
        Check if vehicle is overspeeding.
        
        Returns:
            list: ViolationEvent objects
        """
        violations = []
        
        speed_kmh, crossed = self.speed_calculator.calculate_speed_kmh(track_history)
        
        if speed_kmh > self.speed_threshold_kmh:
            violation_id = f"SPEED_{self.violation_counter}_{int(datetime.now(timezone.utc).timestamp() * 1000)}"
            self.violation_counter += 1
            
            violation = ViolationEvent(
                violation_id=violation_id,
                violation_type='overspeeding',
                track_id=track_id,
                vehicle_class=vehicle_class,
                timestamp=datetime.now(timezone.utc).isoformat(),
                metadata={
                    'detected_speed_kmh': round(speed_kmh, 2),
                    'speed_limit_kmh': self.speed_threshold_kmh,
                    'excess_speed_kmh': round(speed_kmh - self.speed_threshold_kmh, 2)
                },
                severity='high' if speed_kmh > self.speed_threshold_kmh * 1.5 else 'medium'
            )
            
            violations.append(violation)
            logger.warning(f"Overspeeding detected: Track {track_id} at {speed_kmh:.1f} km/h "
                          f"(limit: {self.speed_threshold_kmh} km/h)")
        
        return violations
    
    def check_helmet(self,
                    track_id: int,
                    rider_detection: Dict,
                    motorcycle_detection: Dict,
                    frame: np.ndarray) -> List[ViolationEvent]:
        """
        Check if motorcycle rider is wearing helmet.
        
        Returns:
            list: ViolationEvent objects
        """
        violations = []
        
        helmet_detected, confidence = self.helmet_detector.detect_helmet(
            frame,
            rider_detection['bbox'],
            rider_detection['center']
        )
        
        if not helmet_detected:
            violation_id = f"HELMET_{self.violation_counter}_{int(datetime.now(timezone.utc).timestamp() * 1000)}"
            self.violation_counter += 1
            
            violation = ViolationEvent(
                violation_id=violation_id,
                violation_type='helmet',
                track_id=track_id,
                vehicle_class='motorcycle',
                timestamp=datetime.now(timezone.utc).isoformat(),
                metadata={
                    'helmet_confidence': round(float(confidence), 2),
                    'rider_center': rider_detection['center']
                },
                severity='high'
            )
            
            violations.append(violation)
            logger.warning(f"Helmet violation: Track {track_id}, confidence={confidence:.2f}")
        
        return violations
    
    def check_signal_jump(self,
                         track_id: int,
                         vehicle_class: str,
                         track_history: List[Dict],
                         signal_state: str,
                         frame: np.ndarray) -> List[ViolationEvent]:
        """
        Check if vehicle jumped red signal.
        
        Returns:
            list: ViolationEvent objects
        """
        violations = []
        
        violation_detected, reason = self.signal_detector.has_crossed_stop_line(
            track_history,
            signal_state
        )
        
        if violation_detected:
            violation_id = f"SIGNAL_{self.violation_counter}_{int(datetime.now(timezone.utc).timestamp() * 1000)}"
            self.violation_counter += 1
            
            violation = ViolationEvent(
                violation_id=violation_id,
                violation_type='signal_jump',
                track_id=track_id,
                vehicle_class=vehicle_class,
                timestamp=datetime.now(timezone.utc).isoformat(),
                metadata={
                    'signal_state': signal_state,
                    'reason': reason
                },
                severity='high'
            )
            
            violations.append(violation)
            logger.warning(f"Signal jump detected: Track {track_id}, {reason}")
        
        return violations
    
    def process_frame(self,
                     frame: np.ndarray,
                     tracked_objects: Dict,
                     signal_state: str = 'GREEN') -> List[ViolationEvent]:
        """
        Process a frame and detect all violations.
        
        Args:
            frame: Video frame
            tracked_objects: Dict of Track objects from tracker
            signal_state: Current traffic signal state
            
        Returns:
            list: List of ViolationEvent objects detected
        """
        violations = []
        
        for track_id, track in tracked_objects.items():
            # Check overspeeding
            if track.class_name != 'person':
                speed_violations = self.check_overspeeding(
                    track_id,
                    track.class_name,
                    track.history,
                    frame
                )
                violations.extend(speed_violations)
            
            # Check signal jump
            signal_violations = self.check_signal_jump(
                track_id,
                track.class_name,
                track.history,
                signal_state,
                frame
            )
            violations.extend(signal_violations)
        
        return violations
