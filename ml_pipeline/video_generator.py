"""
Video Evidence Generation Module - Phase 2
Purpose: Generate video clips from violation events (3 sec before + 3 sec after).

Features:
- Frame buffer for rolling window of frames
- Video clip generation in MP4 format
- Multiple codec support
- Compression options
"""

import cv2
import numpy as np
from pathlib import Path
from typing import List, Deque, Tuple
from collections import deque
import logging
from datetime import datetime, timezone
import os

logger = logging.getLogger(__name__)


class FrameBuffer:
    """Circular buffer to store recent frames for evidence generation."""
    
    def __init__(self,
                 max_frames: int = 300,  # 10 seconds at 30 FPS
                 fps: int = 30):
        """
        Initialize frame buffer.
        
        Args:
            max_frames: Maximum frames to store
            fps: Frames per second (for duration calculation)
        """
        self.max_frames = max_frames
        self.fps = fps
        self.buffer: Deque = deque(maxlen=max_frames)
        
        logger.info(f"FrameBuffer initialized: max_frames={max_frames}, duration={max_frames/fps:.1f}s")
    
    def add_frame(self, frame: np.ndarray, frame_id: int, timestamp: str = None):
        """
        Add frame to buffer.
        
        Args:
            frame: Frame to buffer
            frame_id: Frame number
            timestamp: Optional timestamp
        """
        frame_data = {
            'frame': frame.copy(),
            'frame_id': frame_id,
            'timestamp': timestamp or datetime.now(timezone.utc).isoformat()
        }
        self.buffer.append(frame_data)
    
    def get_frames_around(self,
                         frame_id: int,
                         before_frames: int = 90,  # 3 sec at 30 FPS
                         after_frames: int = 90) -> List[dict]:
        """
        Get frames before and after a given frame ID.
        
        Args:
            frame_id: Target frame ID
            before_frames: Frames to include before
            after_frames: Frames to include after
            
        Returns:
            list: List of frame dicts
        """
        frames_list = list(self.buffer)
        
        # Find frames around target frame_id
        target_indices = [i for i, f in enumerate(frames_list) if f['frame_id'] == frame_id]
        
        if not target_indices:
            # Find closest frame
            id_diffs = [abs(f['frame_id'] - frame_id) for f in frames_list]
            target_idx = id_diffs.index(min(id_diffs))
        else:
            target_idx = target_indices[-1]  # Use latest occurrence
        
        # Get before and after
        start_idx = max(0, target_idx - before_frames)
        end_idx = min(len(frames_list), target_idx + after_frames + 1)
        
        selected_frames = frames_list[start_idx:end_idx]
        
        logger.info(f"Retrieved {len(selected_frames)} evidence frames around frame {frame_id}")
        
        return selected_frames
    
    def clear(self):
        """Clear all frames from buffer."""
        self.buffer.clear()


class VideoClipGenerator:
    """Generate MP4 video clips from frame sequences."""
    
    CODEC_OPTIONS = {
        'mp4v': cv2.VideoWriter_fourcc(*'mp4v'),  # MP4 codec
        'avc1': cv2.VideoWriter_fourcc(*'avc1'),  # H.264 codec
        'mjpg': cv2.VideoWriter_fourcc(*'MJPG'),  # Motion JPEG
    }
    
    def __init__(self,
                 output_dir: str = './evidence_videos',
                 codec: str = 'mp4v',
                 fps: int = 30,
                 quality: int = 80):
        """
        Initialize video generator.
        
        Args:
            output_dir: Directory to save video clips
            codec: Video codec to use ('mp4v', 'avc1', 'mjpg')
            fps: Output video FPS
            quality: Video quality (1-100)
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.codec = codec
        self.fps = fps
        self.quality = quality
        
        if codec not in self.CODEC_OPTIONS:
            logger.warning(f"Codec {codec} not found, using mp4v")
            self.codec = 'mp4v'
        
        logger.info(f"VideoClipGenerator initialized: output_dir={output_dir}, "
                   f"codec={codec}, fps={fps}, quality={quality}")
    
    def generate_clip(self,
                     frames: List[dict],
                     violation_id: str,
                     violation_type: str,
                     frame_width: int = 1280,
                     frame_height: int = 720,
                     draw_metadata: bool = True) -> str:
        """
        Generate MP4 video clip from frames.
        
        Args:
            frames: List of frame dicts with 'frame' and 'frame_id' keys
            violation_id: Unique violation identifier
            violation_type: Type of violation
            frame_width: Video width
            frame_height: Video height
            draw_metadata: Whether to draw violation info on video
            
        Returns:
            str: Path to generated video file
        """
        if not frames:
            logger.error("No frames provided for video generation")
            return None
        
        try:
            # Generate filename
            timestamp = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
            filename = f"{violation_type}_{violation_id}_{timestamp}.mp4"
            output_path = self.output_dir / filename
            
            # Initialize video writer
            fourcc = self.CODEC_OPTIONS[self.codec]
            writer = cv2.VideoWriter(
                str(output_path),
                fourcc,
                self.fps,
                (frame_width, frame_height)
            )
            
            if not writer.isOpened():
                logger.error(f"Failed to open VideoWriter for {output_path}")
                return None
            
            # Write frames
            frame_count = 0
            for frame_data in frames:
                frame = frame_data['frame']
                frame_id = frame_data['frame_id']
                
                # Resize if needed
                if frame.shape[:2] != (frame_height, frame_width):
                    frame = cv2.resize(frame, (frame_width, frame_height))
                
                # Draw metadata if requested
                if draw_metadata:
                    frame = self._draw_frame_info(
                        frame,
                        violation_type,
                        frame_id,
                        frame_count,
                        len(frames)
                    )
                
                writer.write(frame)
                frame_count += 1
            
            writer.release()
            
            file_size = os.path.getsize(output_path) / (1024 * 1024)  # MB
            logger.info(f"Video clip generated: {output_path} ({file_size:.2f} MB, "
                       f"{frame_count} frames)")
            
            return str(output_path)
            
        except Exception as e:
            logger.error(f"Error generating video clip: {str(e)}")
            return None
    
    def _draw_frame_info(self,
                        frame: np.ndarray,
                        violation_type: str,
                        frame_id: int,
                        current_frame: int,
                        total_frames: int) -> np.ndarray:
        """Draw violation info on frame."""
        frame_vis = frame.copy()
        
        # Draw violation type
        text1 = f"Violation: {violation_type.upper()}"
        cv2.putText(frame_vis, text1, (10, 30), cv2.FONT_HERSHEY_SIMPLEX,
                   1, (0, 0, 255), 2)
        
        # Draw frame count
        text2 = f"Frame {current_frame}/{total_frames}"
        cv2.putText(frame_vis, text2, (10, 70), cv2.FONT_HERSHEY_SIMPLEX,
                   0.7, (255, 255, 0), 2)
        
        # Draw timestamp
        timestamp = datetime.now(timezone.utc).strftime('%H:%M:%S')
        cv2.putText(frame_vis, f"Time: {timestamp}", (10, 110), cv2.FONT_HERSHEY_SIMPLEX,
                   0.7, (0, 255, 0), 2)
        
        return frame_vis
    
    def generate_compilation_clip(self,
                                 violations_frames: List[Tuple[str, List[dict]]],
                                 output_name: str = 'compilation',
                                 frame_width: int = 1280,
                                 frame_height: int = 720) -> str:
        """
        Generate a compilation clip with multiple violations.
        
        Args:
            violations_frames: List of (violation_type, frames) tuples
            output_name: Name of output file
            frame_width: Video width
            frame_height: Video height
            
        Returns:
            str: Path to generated video file
        """
        all_frames = []
        
        for violation_type, frames in violations_frames:
            for frame_data in frames:
                frame = frame_data['frame'].copy()
                # Add violation type indicator
                cv2.putText(frame, f"Violation: {violation_type}", (10, 30),
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
                all_frames.append(frame)
        
        if not all_frames:
            logger.error("No frames for compilation")
            return None
        
        try:
            timestamp = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
            filename = f"{output_name}_{timestamp}.mp4"
            output_path = self.output_dir / filename
            
            fourcc = self.CODEC_OPTIONS[self.codec]
            writer = cv2.VideoWriter(
                str(output_path),
                fourcc,
                self.fps,
                (frame_width, frame_height)
            )
            
            for frame in all_frames:
                if frame.shape[:2] != (frame_height, frame_width):
                    frame = cv2.resize(frame, (frame_width, frame_height))
                writer.write(frame)
            
            writer.release()
            
            logger.info(f"Compilation video generated: {output_path}")
            return str(output_path)
            
        except Exception as e:
            logger.error(f"Error generating compilation: {str(e)}")
            return None
    
    def get_output_dir(self) -> Path:
        """Get output directory path."""
        return self.output_dir


def main():
    """Test the video generation module."""
    import time
    from detector import VehicleDetector
    from tracker import ByteTracker
    
    logging.basicConfig(level=logging.INFO)
    
    # Initialize components
    detector = VehicleDetector(model_name='yolov8n.pt')
    tracker = ByteTracker()
    frame_buffer = FrameBuffer(max_frames=300)  # 10 seconds
    video_gen = VideoClipGenerator(output_dir='./evidence_videos')
    
    # Open webcam
    cap = cv2.VideoCapture(1)
    if not cap.isOpened():
        logger.error("Cannot open camera")
        return
    
    logger.info("Recording for 10 seconds. Press 'q' to exit early.")
    
    frame_id = 0
    start_time = time.time()
    
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            # Add frame to buffer
            frame_buffer.add_frame(frame, frame_id)
            
            # Detect and track
            detections = detector.detect(frame)
            tracked_result = tracker.update(detections)
            
            frame_id += 1
            
            # Stop after 10 seconds
            if time.time() - start_time > 10:
                break
            
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
    
    finally:
        cap.release()
        cv2.destroyAllWindows()
        
        # Generate sample video from last frame
        if frame_id > 90:
            target_frame_id = frame_id - 50
            evidence_frames = frame_buffer.get_frames_around(target_frame_id)
            
            if evidence_frames:
                clip_path = video_gen.generate_clip(
                    evidence_frames,
                    violation_id='TEST_001',
                    violation_type='test'
                )
                
                logger.info(f"Sample clip saved to: {clip_path}")
    

if __name__ == "__main__":
    main()
