"""
YOLO Flag Detection Module for ORBIT UAV.
Detects 4 classes of flags in aerial search zone and marks target flag.
"""

from pathlib import Path


class FlagDetector:
    def __init__(self, model_path: str = "data/weights/yolov8n_flags.pt", conf_thresh: float = 0.5):
        self.model_path = model_path
        self.conf_thresh = conf_thresh
        self.model = None

    def load_model(self):
        """Loads Ultralytics YOLO model."""
        if Path(self.model_path).exists():
            from ultralytics import YOLO
            self.model = YOLO(self.model_path)
            print(f"[Detector] Model loaded from {self.model_path}")
        else:
            print(f"[Detector WARNING] Model file {self.model_path} not found. Running in dummy mode.")

    def detect(self, frame):
        """
        Runs inference on an input frame.
        Returns a list of detections: [{"bbox": (x1, y1, x2, y2), "center": (u, v), "class_name": str, "conf": float}]
        """
        if self.model is None:
            return []

        results = self.model(frame, conf=self.conf_thresh, verbose=False)
        detections = []

        for r in results:
            boxes = r.boxes
            for box in boxes:
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                cls_id = int(box.cls[0].item())
                cls_name = self.model.names[cls_id]
                conf = float(box.conf[0].item())
                u_center = (x1 + x2) / 2.0
                v_center = (y1 + y2) / 2.0

                detections.append({
                    "bbox": (x1, y1, x2, y2),
                    "center": (u_center, v_center),
                    "class_name": cls_name,
                    "confidence": conf
                })

        return detections
