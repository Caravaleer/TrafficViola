"""
Vehicle Detection Module - Phase 2
Purpose: Load and run YOLO model for vehicle and person detection.

Features:
- YOLOv8 model loading (nano/small/medium variants)
- Vehicle detection (car, truck, bus, motorcycle)
- Person detection (for helmet detection in Phase 2)
- Confidence filtering
- Efficient inference with GPU/CPU support
"""

import cv2
import torch
import numpy as np
from ultralytics import YOLO
from typing import List, Dict, Tuple
import logging
from pathlib import Path
import os

logger = logging.getLogger(__name__)


class VehicleDetector:
    """
    YOLOv8 Object Detection for vehicles and persons.
    """
    
    # COCO class names relevant to traffic violations
    VEHICLE_CLASSES = {
        'car': 2,
        'motorcycle': 3,
        'bus': 5,
        'truck': 7,
        'person': 0
    }
    
    def __init__(self, 
                 model_name='yolov8m.pt',
                 confidence_threshold=0.5,
                 device=None):
        """
        Initialize the YOLO detector.
        
        Args:
            model_name (str): YOLO model variant
                'yolov8n.pt' - Nano (fast, lower accuracy)
                'yolov8s.pt' - Small (balanced)
                'yolov8m.pt' - Medium (default, good accuracy)
                'yolov8l.pt' - Large (slower, higher accuracy)
            confidence_threshold (float): Minimum confidence score (0-1)
            device (str or None): 'cuda' for GPU, 'cpu', or None for auto-detect
        """
        self.model_name = model_name
        self.confidence_threshold = confidence_threshold
        
        # Auto-detect device
        if device is None:
            self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        else:
            self.device = device
        
        logger.info(f"Initializing YOLO detector with model: {model_name}")
        logger.info(f"Using device: {self.device}")
        
        try:
            # Load the YOLO model
            self.model = YOLO(model_name)
            self.model.to(self.device)
            logger.info(f"YOLO model loaded successfully on {self.device}")
        except Exception as e:
            logger.error(f"Failed to load YOLO model: {str(e)}")
            raise
        
        self.inference_time = 0
        self.detection_count = 0
    
    def detect(self, frame: np.ndarray) -> Dict:
        """
        Run YOLO detection on a frame.
        
        Args:
            frame (np.ndarray): Input frame (BGR format from OpenCV)
            
        Returns:
            dict: Detection results with keys:
                - 'boxes': List of [x1, y1, x2, y2, confidence, class_id]
                - 'vehicles': List of vehicle detections
                - 'persons': List of person detections
                - 'inference_time': Time taken for inference (ms)
        """
        try:
            import time
            start_time = time.time()
            
            # Run inference
            results = self.model(frame, conf=self.confidence_threshold, verbose=False)
            
            self.inference_time = (time.time() - start_time) * 1000  # Convert to ms
            
            detections = {
                'boxes': [],
                'vehicles': [],
                'persons': [],
                'inference_time': self.inference_time,
                'frame_shape': frame.shape
            }
            
            if results and len(results) > 0:
                result = results[0]
                
                if result.boxes is not None:
                    boxes = result.boxes.data.cpu().numpy()  # [x1, y1, x2, y2, conf, cls]
                    
                    for box in boxes:
                        x1, y1, x2, y2, conf, cls_id = box
                        cls_id = int(cls_id)
                        cls_name = result.names.get(cls_id, 'unknown')
                        
                        detection = {
                            'bbox': [int(x1), int(y1), int(x2), int(y2)],
                            'confidence': float(conf),
                            'class_id': cls_id,
                            'class_name': cls_name,
                            'width': int(x2 - x1),
                            'height': int(y2 - y1),
                            'center': [int((x1 + x2) / 2), int((y1 + y2) / 2)]
                        }
                        
                        detections['boxes'].append(detection)
                        
                        # Categorize detections
                        if cls_name == 'person':
                            detections['persons'].append(detection)
                        elif cls_name in ['car', 'motorcycle', 'bus', 'truck']:
                            detections['vehicles'].append(detection)
                
                self.detection_count += 1
            
            return detections
            
        except Exception as e:
            logger.error(f"Error in detection: {str(e)}")
            return {
                'boxes': [],
                'vehicles': [],
                'persons': [],
                'inference_time': 0,
                'error': str(e)
            }
    
    def filter_detections(self, 
                         detections: Dict, 
                         class_names: List[str] = None) -> Dict:
        """
        Filter detections by class name.
        
        Args:
            detections (dict): Detection results from detect()
            class_names (list): List of class names to keep ['car', 'person', ...]
            
        Returns:
            dict: Filtered detections
        """
        if class_names is None:
            return detections
        
        filtered = {
            'boxes': [d for d in detections['boxes'] if d['class_name'] in class_names],
            'vehicles': [d for d in detections['vehicles'] if d['class_name'] in class_names],
            'persons': [d for d in detections['persons'] if d['class_name'] in class_names],
            'inference_time': detections['inference_time'],
            'frame_shape': detections.get('frame_shape')
        }
        
        return filtered
    
    def visualize_detections(self, 
                            frame: np.ndarray, 
                            detections: Dict,
                            show_confidence=True) -> np.ndarray:
        """
        Draw bounding boxes on frame.
        
        Args:
            frame (np.ndarray): Input frame
            detections (dict): Detection results
            show_confidence (bool): Whether to show confidence scores
            
        Returns:
            np.ndarray: Frame with drawn boxes
        """
        frame_vis = frame.copy()
        
        colors = {
            'car': (0, 255, 0),        # Green
            'motorcycle': (255, 0, 0),  # Blue
            'bus': (0, 0, 255),        # Red
            'truck': (255, 255, 0),    # Cyan
            'person': (0, 255, 255)    # Yellow
        }
        
        for detection in detections['boxes']:
            x1, y1, x2, y2 = detection['bbox']
            confidence = detection['confidence']
            class_name = detection['class_name']
            
            color = colors.get(class_name, (127, 127, 127))
            
            # Draw bounding box
            cv2.rectangle(frame_vis, (x1, y1), (x2, y2), color, 2)
            
            # Draw label
            label = f"{class_name}"
            if show_confidence:
                label += f" {confidence:.2f}"
            
            label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(frame_vis, (x1, y1 - 20), (x1 + label_size[0], y1), color, -1)
            cv2.putText(frame_vis, label, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, 
                       (255, 255, 255), 1)
        
        return frame_vis
    
    def get_statistics(self) -> Dict:
        """Get inference statistics."""
        return {
            'inference_time_ms': self.inference_time,
            'total_detections': self.detection_count,
            'device': self.device,
            'model_name': self.model_name
        }


def main():
    """Test the detector module."""
    import time
    
    logging.basicConfig(level=logging.INFO)
    
    # Initialize detector
    detector = VehicleDetector(model_name='yolov8n.pt', confidence_threshold=0.5)
    
    # Open webcam
    cap = cv2.VideoCapture(1)
    
    if not cap.isOpened():
        logger.error("Cannot open camera")
        return
    
    logger.info("Press 'q' to exit")
    
    frame_count = 0
    total_inference_time = 0
    
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            # Run detection
            detections = detector.detect(frame)
            total_inference_time += detections['inference_time']
            frame_count += 1
            
            # Visualize
            frame_vis = detector.visualize_detections(frame, detections)
            
            # Add statistics
            stats_text = f"FPS: {1000 / detections['inference_time']:.1f} | " \
                        f"Vehicles: {len(detections['vehicles'])} | " \
                        f"Persons: {len(detections['persons'])}"
            cv2.putText(frame_vis, stats_text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 
                       0.7, (0, 255, 0), 2)
            
            cv2.imshow('YOLO Detection', frame_vis)
            
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
            
            if frame_count % 30 == 0:
                avg_time = total_inference_time / frame_count
                logger.info(f"Frame {frame_count} | Avg inference: {avg_time:.2f}ms | "
                           f"Vehicles: {len(detections['vehicles'])} | "
                           f"Persons: {len(detections['persons'])}")
    
    finally:
        cap.release()
        cv2.destroyAllWindows()
        logger.info(f"Total frames: {frame_count}")
        logger.info(f"Avg inference time: {total_inference_time / frame_count:.2f}ms")


if __name__ == "__main__":
    main()
