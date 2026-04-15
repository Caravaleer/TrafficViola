"""
Edge Device Module - Phase 1
Purpose: Capture video from the laptop's built-in/connected webcam and transmit to backend.

Features:
- Continuous frame capture from webcam (cv2.VideoCapture)
- JPEG compression for efficient transmission
- HTTP POST to transmit frames/video chunks
- Error handling for camera disconnect and network failures
- Configurable parameters (frame rate, quality, server URL)
"""

import cv2
import os
import sys
import time
import json
import base64
import threading
import requests
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv
import logging

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - [%(levelname)s] - %(message)s',
    handlers=[
        logging.FileHandler('edge_capture.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class EdgeDeviceCapture:
    """
    Capture and transmit video frames from the edge device (laptop webcam).
    """
    
    def __init__(self, 
                 camera_id=0,
                 frame_width=1280,
                 frame_height=720,
                 fps=30,
                 jpeg_quality=80,
                 backend_url=None):
        """
        Initialize the edge device capture system.
        
        Args:
            camera_id (int): Camera device ID (0 = default webcam)
            frame_width (int): Frame width in pixels
            frame_height (int): Frame height in pixels
            fps (int): Frames per second target
            jpeg_quality (int): JPEG compression quality (1-100)
            backend_url (str): Backend server URL for frame transmission
        """
        self.camera_id = camera_id
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.fps = fps
        self.frame_interval = 1.0 / fps
        self.jpeg_quality = jpeg_quality
        self.backend_url = backend_url or os.getenv('BACKEND_URL', 'http://localhost:8000/receive_frames')
        
        self.cap = None
        self.is_running = False
        self.frame_count = 0
        self.dropped_frames = 0
        self.transmission_errors = 0
        
        logger.info(f"EdgeDeviceCapture initialized: {frame_width}x{frame_height} @ {fps} FPS")
        logger.info(f"Backend URL: {self.backend_url}")
        logger.info(f"Camera ID: {self.camera_id}")
        
    def initialize_camera(self):
        """
        Initialize the webcam capture device.
        
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            self.cap = cv2.VideoCapture(self.camera_id)
            
            if not self.cap.isOpened():
                logger.error(f"Failed to open camera {self.camera_id}")
                return False
            
            # Set camera properties
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.frame_width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.frame_height)
            self.cap.set(cv2.CAP_PROP_FPS, self.fps)
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Minimize buffer to reduce latency
            
            logger.info("Camera initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error initializing camera: {str(e)}")
            return False
    
    def capture_frame(self):
        """
        Capture a single frame from the camera.
        
        Returns:
            tuple: (success: bool, frame: np.ndarray)
        """
        try:
            ret, frame = self.cap.read()
            if not ret:
                logger.warning("Failed to read frame from camera")
                self.dropped_frames += 1
                return False, None
            
            return True, frame
            
        except Exception as e:
            logger.error(f"Error capturing frame: {str(e)}")
            self.dropped_frames += 1
            return False, None
    
    def compress_frame(self, frame):
        """
        Compress frame as JPEG.
        
        Args:
            frame (np.ndarray): Input frame
            
        Returns:
            bytes: JPEG compressed frame
        """
        try:
            ret, encoded = cv2.imencode('.jpg', frame, 
                                       [cv2.IMWRITE_JPEG_QUALITY, self.jpeg_quality])
            if not ret:
                logger.warning("Failed to encode frame as JPEG")
                return None
            
            return encoded.tobytes()
            
        except Exception as e:
            logger.error(f"Error compressing frame: {str(e)}")
            return None
    
    def transmit_frame(self, frame):
        """
        Transmit a single frame to the backend server.
        
        Args:
            frame (np.ndarray): Frame to transmit
            
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            # Compress the frame
            jpeg_data = self.compress_frame(frame)
            if jpeg_data is None:
                return False
            
            # Encode to base64 for JSON transmission
            frame_base64 = base64.b64encode(jpeg_data).decode('utf-8')
            
            # Prepare payload
            payload = {
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'frame_count': self.frame_count,
                'frame_data': frame_base64,
                'frame_width': self.frame_width,
                'frame_height': self.frame_height,
                'jpeg_quality': self.jpeg_quality
            }
            
            # Send to backend
            response = requests.post(
                self.backend_url,
                json=payload,
                timeout=5
            )
            
            if response.status_code == 200:
                return True
            else:
                logger.warning(f"Backend returned status {response.status_code}")
                self.transmission_errors += 1
                return False
                
        except requests.exceptions.Timeout:
            logger.warning("Transmission timeout - backend may be unavailable")
            self.transmission_errors += 1
            return False
            
        except requests.exceptions.ConnectionError:
            logger.warning("Connection error - cannot reach backend")
            self.transmission_errors += 1
            return False
            
        except Exception as e:
            logger.error(f"Error transmitting frame: {str(e)}")
            self.transmission_errors += 1
            return False
    
    def capture_and_stream_loop(self):
        """
        Main loop: continuously capture frames and transmit them.
        """
        logger.info("Starting capture and stream loop...")
        self.is_running = True
        last_frame_time = time.time()
        
        try:
            while self.is_running:
                # Respect the frame rate
                time_since_last_frame = time.time() - last_frame_time
                if time_since_last_frame < self.frame_interval:
                    time.sleep(self.frame_interval - time_since_last_frame)
                
                # Capture frame
                success, frame = self.capture_frame()
                if not success or frame is None:
                    continue
                
                self.frame_count += 1
                
                # Transmit frame to backend
                self.transmit_frame(frame)
                
                last_frame_time = time.time()
                
                # Log statistics every 300 frames (~10 seconds at 30 FPS)
                if self.frame_count % 300 == 0:
                    logger.info(
                        f"Processed {self.frame_count} frames | "
                        f"Dropped: {self.dropped_frames} | "
                        f"Transmission Errors: {self.transmission_errors}"
                    )
                
        except KeyboardInterrupt:
            logger.info("Capture loop interrupted by user")
            
        except Exception as e:
            logger.error(f"Unexpected error in capture loop: {str(e)}")
            
        finally:
            self.stop()
    
    def start(self):
        """
        Start the edge device capture system.
        
        Returns:
            bool: True if successful, False otherwise
        """
        if not self.initialize_camera():
            logger.error("Failed to initialize camera")
            return False
        
        # Start capture loop in a separate thread
        capture_thread = threading.Thread(target=self.capture_and_stream_loop, daemon=True)
        capture_thread.start()
        
        logger.info("Edge device capture started")
        return True
    
    def stop(self):
        """Stop the edge device capture and clean up resources."""
        logger.info("Stopping edge device capture...")
        self.is_running = False
        
        if self.cap is not None:
            self.cap.release()
        
        logger.info(
            f"Final Statistics:\n"
            f"  Total Frames Captured: {self.frame_count}\n"
            f"  Dropped Frames: {self.dropped_frames}\n"
            f"  Transmission Errors: {self.transmission_errors}"
        )
    
    def keep_alive(self):
        """
        Keep the main thread alive while capture runs in background.
        Press Ctrl+C to stop.
        """
        try:
            while self.is_running:
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("Shutting down...")
            self.stop()


def main():
    """Main entry point for the edge device capture module."""
    
    # Configuration from environment or defaults
    config = {
        'camera_id': int(os.getenv('CAMERA_ID', 0)),
        'frame_width': int(os.getenv('FRAME_WIDTH', 1280)),
        'frame_height': int(os.getenv('FRAME_HEIGHT', 720)),
        'fps': int(os.getenv('FPS', 30)),
        'jpeg_quality': int(os.getenv('JPEG_QUALITY', 80)),
        'backend_url': os.getenv('BACKEND_URL', 'http://localhost:8000/receive_frames')
    }
    
    logger.info(f"Starting with config: {config}")
    
    # Initialize and start the capture system
    capture_system = EdgeDeviceCapture(**config)
    
    if not capture_system.start():
        logger.error("Failed to start capture system")
        sys.exit(1)
    
    # Keep the application running
    capture_system.keep_alive()


if __name__ == "__main__":
    main()
