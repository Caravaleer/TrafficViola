"""
WebSocket-based Frame Transmission Module (Alternative to HTTP)
Purpose: Stream frames to backend using WebSocket for lower latency.

This is an optional advanced module. The HTTP version (edge_capture.py) is the primary module.
"""

import cv2
import asyncio
import base64
from datetime import datetime, timezone
import logging
import websockets
import json
import os
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - [%(levelname)s] - %(message)s'
)
logger = logging.getLogger(__name__)


class WebSocketFrameTransmitter:
    """Stream frames to backend via WebSocket for lower latency."""
    
    def __init__(self, 
                 camera_id=1,
                 frame_width=1280,
                 frame_height=720,
                 fps=30,
                 jpeg_quality=80,
                 backend_ws_url=None):
        """
        Initialize WebSocket frame transmitter.
        
        Args:
            camera_id: Webcam device ID
            frame_width: Frame width
            frame_height: Frame height
            fps: Frames per second
            jpeg_quality: JPEG compression quality
            backend_ws_url: WebSocket server URL (e.g., ws://localhost:8000/ws/frames)
        """
        self.camera_id = camera_id
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.fps = fps
        self.frame_interval = 1.0 / fps
        self.jpeg_quality = jpeg_quality
        self.backend_ws_url = backend_ws_url or os.getenv('BACKEND_WS_URL', 
                                                            'ws://localhost:8000/ws/frames')
        
        self.cap = None
        self.is_running = False
        self.frame_count = 0
        
        logger.info(f"WebSocketFrameTransmitter initialized: {frame_width}x{frame_height} @ {fps} FPS")
        logger.info(f"Backend WS URL: {self.backend_ws_url}")
    
    def initialize_camera(self):
        """Initialize the webcam."""
        try:
            self.cap = cv2.VideoCapture(self.camera_id)
            if not self.cap.isOpened():
                logger.error(f"Failed to open camera {self.camera_id}")
                return False
            
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.frame_width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.frame_height)
            self.cap.set(cv2.CAP_PROP_FPS, self.fps)
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            
            logger.info("Camera initialized successfully")
            return True
        except Exception as e:
            logger.error(f"Error initializing camera: {str(e)}")
            return False
    
    async def stream_frames(self):
        """Main coroutine: stream frames via WebSocket."""
        try:
            async with websockets.connect(self.backend_ws_url) as websocket:
                logger.info(f"Connected to WebSocket server: {self.backend_ws_url}")
                
                self.is_running = True
                last_frame_time = asyncio.get_event_loop().time()
                
                while self.is_running:
                    # Capture frame
                    ret, frame = self.cap.read()
                    if not ret:
                        logger.warning("Failed to read frame")
                        continue
                    
                    self.frame_count += 1
                    
                    # Compress frame
                    ret, encoded = cv2.imencode('.jpg', frame, 
                                               [cv2.IMWRITE_JPEG_QUALITY, self.jpeg_quality])
                    if not ret:
                        continue
                    
                    # Encode to base64
                    frame_base64 = base64.b64encode(encoded.tobytes()).decode('utf-8')
                    
                    # Prepare payload
                    payload = {
                        'timestamp': datetime.now(timezone.utc).isoformat(),
                        'frame_count': self.frame_count,
                        'frame_data': frame_base64,
                        'frame_width': self.frame_width,
                        'frame_height': self.frame_height,
                        'jpeg_quality': self.jpeg_quality
                    }
                    
                    # Send via WebSocket
                    try:
                        await websocket.send(json.dumps(payload))
                    except Exception as e:
                        logger.error(f"Failed to send frame: {str(e)}")
                    
                    # Control frame rate
                    current_time = asyncio.get_event_loop().time()
                    elapsed = current_time - last_frame_time
                    if elapsed < self.frame_interval:
                        await asyncio.sleep(self.frame_interval - elapsed)
                    last_frame_time = asyncio.get_event_loop().time()
                    
                    # Log statistics
                    if self.frame_count % 300 == 0:
                        logger.info(f"Processed {self.frame_count} frames")
                        
        except websockets.exceptions.ConnectionClosed:
            logger.error("WebSocket connection closed")
        except Exception as e:
            logger.error(f"Error in stream_frames: {str(e)}")
        finally:
            self.stop()
    
    def start(self):
        """Start streaming frames."""
        if not self.initialize_camera():
            logger.error("Failed to initialize camera")
            return False
        
        try:
            asyncio.run(self.stream_frames())
        except KeyboardInterrupt:
            logger.info("Streaming stopped by user")
        
        return True
    
    def stop(self):
        """Stop streaming and cleanup."""
        self.is_running = False
        if self.cap is not None:
            self.cap.release()
        logger.info(f"Streaming stopped. Total frames: {self.frame_count}")


if __name__ == "__main__":
    transmitter = WebSocketFrameTransmitter()
    transmitter.start()
