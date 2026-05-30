import cv2
import numpy as np
from loguru import logger

try:
    import easyocr
    _reader = None
except ImportError:
    easyocr = None
    logger.warning("EasyOCR not available")


class OCRReader:
    def __init__(self, languages: list[str] | None = None):
        self._reader = None
        self._languages = languages or ["en"]
        self._init_reader()

    def _init_reader(self):
        if easyocr is None:
            return
        try:
            self._reader = easyocr.Reader(self._languages, gpu=True)
            logger.info("OCR reader initialized (GPU)")
        except Exception:
            self._reader = easyocr.Reader(self._languages, gpu=False)
            logger.info("OCR reader initialized (CPU)")

    def read_text(self, image: np.ndarray, preprocess: bool = True) -> list[dict]:
        if self._reader is None:
            return []

        if preprocess:
            image = self._preprocess(image)

        results = self._reader.readtext(image)
        parsed = []
        for bbox, text, confidence in results:
            parsed.append({
                "text": text,
                "confidence": confidence,
                "bbox": bbox,
            })
        return parsed

    def read_item_name(self, image: np.ndarray) -> str | None:
        results = self.read_text(image)
        if results:
            return results[0]["text"]
        return None

    @staticmethod
    def _preprocess(image: np.ndarray) -> np.ndarray:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        _, binary = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY)
        scaled = cv2.resize(binary, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        return scaled

    @staticmethod
    def extract_colored_text(image: np.ndarray, color: str) -> np.ndarray:
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

        color_ranges = {
            "white": ((0, 0, 200), (180, 30, 255)),
            "blue": ((100, 100, 100), (130, 255, 255)),    # magic
            "yellow": ((20, 100, 100), (35, 255, 255)),     # rare
            "green": ((35, 100, 100), (85, 255, 255)),      # set
            "gold": ((15, 150, 150), (25, 255, 255)),       # unique
            "orange": ((10, 150, 150), (20, 255, 255)),     # runeword
        }

        if color not in color_ranges:
            return image

        lower, upper = color_ranges[color]
        mask = cv2.inRange(hsv, np.array(lower), np.array(upper))
        return cv2.bitwise_and(image, image, mask=mask)
