"""
RTSP Video Stream Capture & Ingestion Utility.
Connects to Siyi A8 Mini IP Stream over the Ubiquiti high-speed data link.
"""

import cv2
import time


class StreamCapture:
    def __init__(self, rtsp_url: str):
        self.rtsp_url = rtsp_url
        self.cap = None

    def start(self):
        print(f"[Stream] Opening RTSP stream: {self.rtsp_url}")
        # Using OpenCV VideoCapture with FFMPEG backend
        self.cap = cv2.VideoCapture(self.rtsp_url, cv2.CAP_FFMPEG)
        if not self.cap.isOpened():
            raise ConnectionError(f"Failed to open video stream at {self.rtsp_url}")
        print("[Stream] Connected successfully.")

    def read_frame(self):
        """Reads the latest frame from the camera."""
        if not self.cap or not self.cap.isOpened():
            return False, None
        return self.cap.read()

    def release(self):
        if self.cap:
            self.cap.release()
            print("[Stream] Released.")
