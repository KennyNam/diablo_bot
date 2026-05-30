import cv2
import numpy as np
import mss
from loguru import logger


class ScreenCapture:
    def __init__(self, settings: dict):
        self._settings = settings
        self._sct = mss.mss()
        self._monitor = self._sct.monitors[1]  # Primary monitor
        logger.info(f"Screen capture initialized ({self._monitor['width']}x{self._monitor['height']})")

    def grab(self) -> np.ndarray | None:
        try:
            screenshot = self._sct.grab(self._monitor)
            frame = np.array(screenshot)
            # mss returns BGRA, convert to BGR
            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
            return frame
        except Exception as e:
            logger.error(f"Screen capture failed: {e}")
            return None

    def grab_region(self, x: int, y: int, w: int, h: int) -> np.ndarray | None:
        region = {"left": x, "top": y, "width": w, "height": h}
        try:
            screenshot = self._sct.grab(region)
            frame = np.array(screenshot)
            return cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
        except Exception as e:
            logger.error(f"Region capture failed: {e}")
            return None

    def stop(self):
        self._sct.close()
        logger.info("Screen capture stopped")

    @property
    def resolution(self) -> tuple[int, int]:
        return (
            self._settings["game"]["resolution"]["width"],
            self._settings["game"]["resolution"]["height"],
        )
