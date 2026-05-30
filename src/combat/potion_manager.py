import time

import cv2
import numpy as np
from loguru import logger

from src.core.game_controller import GameController

# HP/MP globe regions on 1920x1080
HP_GLOBE_REGION = (30, 520, 120, 120)
MP_GLOBE_REGION = (1770, 520, 120, 120)
MERC_HP_REGION = (10, 10, 120, 15)  # Mercenary HP bar (top-left)


class PotionManager:
    def __init__(self, controller: GameController, settings: dict):
        self._controller = controller
        self._hp_threshold = settings["character"]["potion_hp_threshold"]
        self._mp_threshold = settings["character"]["potion_mp_threshold"]
        self._merc_enabled = settings["character"]["mercenary_enabled"]
        self._merc_hp_threshold = settings["character"]["mercenary_potion_hp_threshold"]
        self._last_hp_potion_time = 0
        self._last_mp_potion_time = 0
        self._potion_cooldown = 1.0

    def check_and_use(self, frame: np.ndarray):
        now = time.time()

        hp_ratio = self._get_hp_ratio(frame)
        if hp_ratio < self._hp_threshold and (now - self._last_hp_potion_time) > self._potion_cooldown:
            self._controller.use_potion(1)  # Slot 1 = HP potion
            self._last_hp_potion_time = now
            logger.debug(f"HP potion used (HP: {hp_ratio:.0%})")

        mp_ratio = self._get_mp_ratio(frame)
        if mp_ratio < self._mp_threshold and (now - self._last_mp_potion_time) > self._potion_cooldown:
            self._controller.use_potion(3)  # Slot 3 = MP potion
            self._last_mp_potion_time = now
            logger.debug(f"MP potion used (MP: {mp_ratio:.0%})")

        if self._merc_enabled:
            merc_hp = self._get_merc_hp_ratio(frame)
            if merc_hp is not None and merc_hp < self._merc_hp_threshold:
                # Shift+potion key feeds mercenary
                self._controller.hold_key("shift", 0.05)
                self._controller.use_potion(1)

    def _get_hp_ratio(self, frame: np.ndarray) -> float:
        return self._measure_globe(frame, HP_GLOBE_REGION, "red")

    def _get_mp_ratio(self, frame: np.ndarray) -> float:
        return self._measure_globe(frame, MP_GLOBE_REGION, "blue")

    def _measure_globe(self, frame: np.ndarray, region: tuple, color: str) -> float:
        x, y, w, h = region
        roi = frame[y:y+h, x:x+w]
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

        if color == "red":
            lower1 = np.array([0, 100, 80])
            upper1 = np.array([10, 255, 255])
            lower2 = np.array([170, 100, 80])
            upper2 = np.array([180, 255, 255])
            mask = cv2.inRange(hsv, lower1, upper1) | cv2.inRange(hsv, lower2, upper2)
        else:  # blue
            lower = np.array([100, 80, 80])
            upper = np.array([130, 255, 255])
            mask = cv2.inRange(hsv, lower, upper)

        total = w * h
        filled = cv2.countNonZero(mask)
        return filled / total if total > 0 else 1.0

    def _get_merc_hp_ratio(self, frame: np.ndarray) -> float | None:
        x, y, w, h = MERC_HP_REGION
        roi = frame[y:y+h, x:x+w]

        # Check if merc HP bar is visible
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        lower_green = np.array([35, 80, 80])
        upper_green = np.array([85, 255, 255])
        mask = cv2.inRange(hsv, lower_green, upper_green)

        filled = cv2.countNonZero(mask)
        total = w * h
        if filled < total * 0.01:  # Bar not visible
            return None

        return filled / total

    def is_player_dead(self, frame: np.ndarray) -> bool:
        hp = self._get_hp_ratio(frame)
        return hp < 0.01
