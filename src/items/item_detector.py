import cv2
import numpy as np
from loguru import logger

from src.vision.ocr import OCRReader


class DetectedItem:
    def __init__(self, name: str, quality: str, x: int, y: int,
                 confidence: float = 0.0):
        self.name = name
        self.quality = quality
        self.x = x
        self.y = y
        self.confidence = confidence

    def __repr__(self):
        return f"DetectedItem({self.name}, {self.quality}, ({self.x},{self.y}))"


# Item text color ranges in HSV
QUALITY_COLORS = {
    "unique": {
        "lower": np.array([15, 150, 150]),
        "upper": np.array([25, 255, 255]),
        "label": "gold/unique",
    },
    "set": {
        "lower": np.array([35, 100, 100]),
        "upper": np.array([85, 255, 255]),
        "label": "green/set",
    },
    "rare": {
        "lower": np.array([20, 100, 100]),
        "upper": np.array([35, 255, 255]),
        "label": "yellow/rare",
    },
    "magic": {
        "lower": np.array([100, 100, 100]),
        "upper": np.array([130, 255, 255]),
        "label": "blue/magic",
    },
    "rune": {
        "lower": np.array([10, 150, 150]),
        "upper": np.array([20, 255, 255]),
        "label": "orange/rune",
    },
    "white": {
        "lower": np.array([0, 0, 200]),
        "upper": np.array([180, 30, 255]),
        "label": "white/normal",
    },
}


class ItemDetector:
    def __init__(self, settings: dict):
        self._settings = settings
        self._ocr = OCRReader()

    def detect(self, frame: np.ndarray) -> list[DetectedItem]:
        """Alt 키가 눌린 상태에서 화면에 표시된 아이템 텍스트를 감지"""
        items = []

        for quality, color_range in QUALITY_COLORS.items():
            detected = self._detect_quality(frame, quality, color_range)
            items.extend(detected)

        return items

    def _detect_quality(self, frame: np.ndarray, quality: str,
                        color_range: dict) -> list[DetectedItem]:
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, color_range["lower"], color_range["upper"])

        # Clean up mask
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 2))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        items = []
        for cnt in contours:
            x, y, w, h = cv2.boundingRect(cnt)

            # Filter by size - item text is typically certain dimensions
            if w < 30 or h < 8 or w > 400 or h > 40:
                continue

            # Extract text region for OCR
            text_region = frame[y:y+h, x:x+w]
            item_name = self._ocr.read_item_name(text_region)

            if item_name and len(item_name) > 2:
                center_x = x + w // 2
                center_y = y + h // 2
                items.append(DetectedItem(item_name, quality, center_x, center_y))
                logger.debug(f"Detected {quality} item: {item_name} at ({center_x},{center_y})")

        return items

    def detect_runes(self, frame: np.ndarray) -> list[DetectedItem]:
        """룬만 특화 감지"""
        return [item for item in self.detect(frame) if item.quality == "rune"]

    def show_loot(self, frame: np.ndarray) -> np.ndarray:
        """Alt 키로 바닥 아이템 표시"""
        # This would be called to press Alt and show ground items
        return frame
