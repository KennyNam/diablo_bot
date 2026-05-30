import cv2
import numpy as np
from loguru import logger


# Minimap region on 1920x1080 screen (top-right corner)
MINIMAP_REGION = (1570, 10, 340, 230)


class MinimapAnalyzer:
    def __init__(self):
        self._last_position = None

    def extract_minimap(self, frame: np.ndarray) -> np.ndarray:
        x, y, w, h = MINIMAP_REGION
        return frame[y:y+h, x:x+w]

    def detect_player_position(self, minimap: np.ndarray) -> tuple[int, int] | None:
        hsv = cv2.cvtColor(minimap, cv2.COLOR_BGR2HSV)
        # Player icon is typically white/bright
        lower = np.array([0, 0, 220])
        upper = np.array([180, 30, 255])
        mask = cv2.inRange(hsv, lower, upper)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            # Find center of the largest bright spot near minimap center
            center_x, center_y = minimap.shape[1] // 2, minimap.shape[0] // 2
            best = None
            best_dist = float("inf")
            for cnt in contours:
                M = cv2.moments(cnt)
                if M["m00"] > 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    dist = ((cx - center_x) ** 2 + (cy - center_y) ** 2) ** 0.5
                    if dist < best_dist:
                        best_dist = dist
                        best = (cx, cy)

            self._last_position = best
            return best

        return self._last_position

    def detect_exits(self, minimap: np.ndarray) -> list[tuple[int, int]]:
        hsv = cv2.cvtColor(minimap, cv2.COLOR_BGR2HSV)
        # Exit markers tend to be specific colors on the minimap
        lower = np.array([0, 100, 100])
        upper = np.array([10, 255, 255])
        mask = cv2.inRange(hsv, lower, upper)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        exits = []
        for cnt in contours:
            M = cv2.moments(cnt)
            if M["m00"] > 0:
                cx = int(M["m10"] / M["m00"])
                cy = int(M["m01"] / M["m00"])
                exits.append((cx, cy))

        return exits

    def detect_waypoint(self, minimap: np.ndarray) -> tuple[int, int] | None:
        hsv = cv2.cvtColor(minimap, cv2.COLOR_BGR2HSV)
        # Waypoint icon - purple/blue marker
        lower = np.array([120, 80, 80])
        upper = np.array([160, 255, 255])
        mask = cv2.inRange(hsv, lower, upper)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            cnt = max(contours, key=cv2.contourArea)
            M = cv2.moments(cnt)
            if M["m00"] > 0:
                return (int(M["m10"] / M["m00"]), int(M["m01"] / M["m00"]))
        return None

    def minimap_to_screen(self, minimap_pos: tuple[int, int],
                          screen_center: tuple[int, int] = (960, 540),
                          scale: float = 10.0) -> tuple[int, int]:
        mx, my = minimap_pos
        mm_center_x = MINIMAP_REGION[2] // 2
        mm_center_y = MINIMAP_REGION[3] // 2
        dx = (mx - mm_center_x) * scale
        dy = (my - mm_center_y) * scale
        return (int(screen_center[0] + dx), int(screen_center[1] + dy))

    def is_player_moving(self, minimap: np.ndarray) -> bool:
        current = self.detect_player_position(minimap)
        if current is None or self._last_position is None:
            return False
        dist = ((current[0] - self._last_position[0]) ** 2 +
                (current[1] - self._last_position[1]) ** 2) ** 0.5
        return dist > 2
