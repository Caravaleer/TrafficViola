"""
Multi-Object Tracking Module - Phase 2
Purpose: Track detected vehicles across frames using ByteTrack-like algorithm.

Features:
- Unique ID assignment for each tracked object
- Centroid-based tracking with distance calculation
- Track lifecycle management (new, active, lost)
- Predictive tracking (extrapolation)
- Track history storage for speed/behavior analysis
"""

import numpy as np
import cv2
from typing import Dict, List, Tuple
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
import math

logger = logging.getLogger(__name__)


@dataclass
class Track:
    """Represents a tracked object across frames."""
    
    track_id: int
    class_name: str
    first_frame: int
    last_frame: int
    last_detection: Dict = field(default_factory=dict)
    history: List[Dict] = field(default_factory=list)
    state: str = 'active'  # 'new', 'active', 'lost', 'confirmed'
    lost_frames: int = 0
    pixels_traveled: float = 0.0
    
    def update(self, detection: Dict, frame_id: int):
        """Update track with new detection."""
        self.last_frame = frame_id
        self.last_detection = detection
        self.state = 'active'
        self.lost_frames = 0
        
        # Calculate distance traveled
        if self.history:
            last_bbox = self.history[-1]['bbox']
            current_center = detection['center']
            last_center = [
                (last_bbox[0] + last_bbox[2]) / 2,
                (last_bbox[1] + last_bbox[3]) / 2
            ]
            distance = math.sqrt(
                (current_center[0] - last_center[0]) ** 2 +
                (current_center[1] - last_center[1]) ** 2
            )
            self.pixels_traveled += distance
        
        # Store in history
        self.history.append({
            'frame_id': frame_id,
            'bbox': detection['bbox'],
            'center': detection['center'],
            'confidence': detection['confidence'],
            'timestamp': datetime.now(timezone.utc).isoformat()
        })
    
    def mark_lost(self):
        """Mark track as lost (not detected in current frame)."""
        self.lost_frames += 1
        if self.lost_frames > 30:  # Lost for more than 30 frames
            self.state = 'lost'
        else:
            self.state = 'inactive'
    
    def get_velocity(self) -> Tuple[float, float]:
        """
        Estimate velocity (pixels per frame) from recent history.
        
        Returns:
            tuple: (dx, dy) velocity components
        """
        if len(self.history) < 2:
            return (0, 0)
        
        recent = self.history[-5:]  # Use last 5 detections
        if len(recent) < 2:
            return (0, 0)
        
        latest = recent[-1]
        earliest = recent[0]
        
        frames_diff = latest['frame_id'] - earliest['frame_id']
        if frames_diff == 0:
            return (0, 0)
        
        dx = (latest['center'][0] - earliest['center'][0]) / frames_diff
        dy = (latest['center'][1] - earliest['center'][1]) / frames_diff
        
        return (dx, dy)
    
    def predict_position(self, frames_ahead: int = 1) -> List[int]:
        """
        Predict future position based on velocity.
        
        Args:
            frames_ahead: Number of frames to predict ahead
            
        Returns:
            list: Predicted [x, y] position
        """
        if not self.history:
            return self.last_detection['center']
        
        current_center = self.history[-1]['center']
        dx, dy = self.get_velocity()
        
        predicted_x = current_center[0] + dx * frames_ahead
        predicted_y = current_center[1] + dy * frames_ahead
        
        return [int(predicted_x), int(predicted_y)]


class ByteTracker:
    """
    Multi-object tracker using centroid distance matching (ByteTrack-inspired).
    """
    
    def __init__(self,
                 max_age=30,
                 min_hits=3,
                 iou_threshold=0.3,
                 track_distance_threshold=50):
        """
        Initialize tracker.
        
        Args:
            max_age: Maximum frames a track can be inactive
            min_hits: Minimum detections before confirming a track
            iou_threshold: IoU threshold for matching
            track_distance_threshold: Max distance (pixels) for centroid matching
        """
        self.max_age = max_age
        self.min_hits = min_hits
        self.iou_threshold = iou_threshold
        self.track_distance_threshold = track_distance_threshold
        
        self.tracks: Dict[int, Track] = {}
        self.next_id = 1
        self.frame_id = 0
        
        logger.info(f"ByteTracker initialized with max_age={max_age}, "
                   f"min_hits={min_hits}, distance_threshold={track_distance_threshold}")
    
    def update(self, detections: Dict) -> Dict:
        """
        Update tracker with new detections.
        
        Args:
            detections (dict): Dictionary from detector.detect() containing:
                - 'boxes': List of detections
                - 'vehicles': Vehicle detections
                
        Returns:
            dict: Tracked objects with unique IDs
        """
        self.frame_id += 1
        
        # Get current detections
        current_dets = detections.get('boxes', [])
        
        # Match detections to existing tracks
        matched, unmatched_dets, unmatched_trks = self._match_detections(current_dets)
        
        # Update matched tracks
        for det_idx, trk_idx in matched:
            self.tracks[trk_idx].update(current_dets[det_idx], self.frame_id)
        
        # Create new tracks for unmatched detections
        for det_idx in unmatched_dets:
            new_track = Track(
                track_id=self.next_id,
                class_name=current_dets[det_idx]['class_name'],
                first_frame=self.frame_id,
                last_frame=self.frame_id,
                state='new'
            )
            new_track.update(current_dets[det_idx], self.frame_id)
            self.tracks[self.next_id] = new_track
            self.next_id += 1
        
        # Mark unmatched tracks as lost
        for trk_idx in unmatched_trks:
            self.tracks[trk_idx].mark_lost()
        
        # Remove dead tracks
        dead_tracks = [tid for tid, track in self.tracks.items() 
                      if track.state == 'lost']
        for tid in dead_tracks:
            del self.tracks[tid]
        
        # Return confirmed tracks (active + inactive but not lost)
        tracked_objects = {
            tid: track for tid, track in self.tracks.items()
            if track.state in ['active', 'inactive', 'confirmed']
        }
        
        return {
            'tracked_objects': tracked_objects,
            'frame_id': self.frame_id,
            'total_active_tracks': len([t for t in self.tracks.values() if t.state == 'active']),
            'total_tracks': len(self.tracks)
        }
    
    def _match_detections(self, detections: List[Dict]) -> Tuple[List[Tuple], List[int], List[int]]:
        """
        Match detections to existing tracks using centroid distance.
        
        Returns:
            tuple: (matched_pairs, unmatched_detections, unmatched_tracks)
        """
        if not detections:
            unmatched_trks = list(self.tracks.keys())
            return [], [], unmatched_trks
        
        if not self.tracks:
            unmatched_dets = list(range(len(detections)))
            return [], unmatched_dets, []
        
        # Calculate distance matrix
        track_ids = list(self.tracks.keys())
        cost_matrix = np.zeros((len(detections), len(self.tracks)))
        
        for det_idx, detection in enumerate(detections):
            det_center = detection['center']
            
            for trk_idx, track_id in enumerate(track_ids):
                track = self.tracks[track_id]
                trk_center = track.last_detection.get('center', [0, 0])
                
                # Calculate centroid distance
                distance = np.sqrt(
                    (det_center[0] - trk_center[0]) ** 2 +
                    (det_center[1] - trk_center[1]) ** 2
                )
                
                # Penalize class mismatch
                if detection['class_name'] != track.class_name:
                    distance += 100
                
                cost_matrix[det_idx, trk_idx] = distance
        
        # Simple greedy matching: lowest cost first
        matched = []
        matched_dets = set()
        matched_trks = set()
        
        # Sort by cost
        for det_idx in range(len(detections)):
            for trk_idx in range(len(track_ids)):
                if (det_idx not in matched_dets and 
                    trk_idx not in matched_trks and
                    cost_matrix[det_idx, trk_idx] < self.track_distance_threshold):
                    
                    matched.append((det_idx, track_ids[trk_idx]))
                    matched_dets.add(det_idx)
                    matched_trks.add(track_ids[trk_idx])
        
        unmatched_dets = [i for i in range(len(detections)) if i not in matched_dets]
        unmatched_trks = [tid for tid in track_ids if tid not in matched_trks]
        
        return matched, unmatched_dets, unmatched_trks
    
    def get_active_tracks(self) -> Dict[int, Track]:
        """Get only active (recently detected) tracks."""
        return {tid: track for tid, track in self.tracks.items()
                if track.state == 'active'}
    
    def get_track_history(self, track_id: int) -> List[Dict]:
        """Get history of a specific track."""
        if track_id in self.tracks:
            return self.tracks[track_id].history
        return []
    
    def visualize_tracks(self, 
                        frame: np.ndarray, 
                        tracked_result: Dict) -> np.ndarray:
        """
        Draw tracked objects on frame.
        
        Args:
            frame (np.ndarray): Input frame
            tracked_result (dict): Output from update()
            
        Returns:
            np.ndarray: Frame with drawn tracks
        """
        frame_vis = frame.copy()
        
        colors = {}  # Cache colors for each track ID
        
        for track_id, track in tracked_result['tracked_objects'].items():
            if not track.history:
                continue
            
            # Generate consistent color for track ID
            if track_id not in colors:
                colors[track_id] = (
                    int(255 * (track_id % 5) / 5),
                    int(255 * ((track_id * 7) % 5) / 5),
                    int(255 * ((track_id * 11) % 5) / 5)
                )
            
            color = colors[track_id]
            
            # Draw bounding box
            bbox = track.last_detection.get('bbox', [0, 0, 0, 0])
            x1, y1, x2, y2 = bbox
            cv2.rectangle(frame_vis, (x1, y1), (x2, y2), color, 2)
            
            # Draw track ID
            label = f"ID: {track_id} | {track.class_name}"
            cv2.putText(frame_vis, label, (x1, y1 - 25), cv2.FONT_HERSHEY_SIMPLEX, 
                       0.5, color, 2)
            
            # Draw track history (trail)
            if len(track.history) > 1:
                for i in range(len(track.history) - 1):
                    pt1 = tuple(track.history[i]['center'])
                    pt2 = tuple(track.history[i + 1]['center'])
                    cv2.line(frame_vis, pt1, pt2, color, 1)
                    cv2.circle(frame_vis, pt2, 3, color, -1)
        
        return frame_vis
    
    def get_statistics(self) -> Dict:
        """Get tracking statistics."""
        active_tracks = self.get_active_tracks()
        return {
            'frame_id': self.frame_id,
            'total_tracks': len(self.tracks),
            'active_tracks': len(active_tracks),
            'next_track_id': self.next_id
        }


def main():
    """Test the tracker module."""
    import cv2
    from detector import VehicleDetector
    
    logging.basicConfig(level=logging.INFO)
    
    # Initialize detector and tracker
    detector = VehicleDetector(model_name='yolov8n.pt')
    tracker = ByteTracker(max_age=30, track_distance_threshold=50)
    
    # Open webcam
    cap = cv2.VideoCapture(1)
    
    if not cap.isOpened():
        logger.error("Cannot open camera")
        return
    
    logger.info("Press 'q' to exit")
    
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            # Detect
            detections = detector.detect(frame)
            
            # Track
            tracked_result = tracker.update(detections)
            
            # Visualize
            frame_vis = detector.visualize_detections(frame, detections)
            frame_vis = tracker.visualize_tracks(frame_vis, tracked_result)
            
            # Add stats
            stats_text = f"Active Tracks: {tracked_result['total_active_tracks']} | " \
                        f"Total: {tracked_result['total_tracks']}"
            cv2.putText(frame_vis, stats_text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 
                       0.7, (0, 255, 0), 2)
            
            cv2.imshow('Detection + Tracking', frame_vis)
            
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
    
    finally:
        cap.release()
        cv2.destroyAllWindows()
        logger.info(f"Final statistics: {tracker.get_statistics()}")


if __name__ == "__main__":
    main()
