from pathlib import Path

import cv2
import numpy as np
from loguru import logger

TEMPLATE_DIR = Path(__file__).parent.parent / "data" / "templates"

# 플레이어는 항상 화면 중앙에 위치
PLAYER_SCREEN_POS = (960, 530)


class OverlayMapAnalyzer:
    """
    오버레이 맵(불투명도 높임) + 화면 하이브리드 분석기.

    오버레이 맵에서 템플릿 매칭으로 목표(워프포인트, 출구 등)를 찾고,
    플레이어(화면 중앙) 기준 상대 좌표를 계산하여 이동 방향을 결정한다.
    """

    def __init__(self):
        self._templates: dict[str, np.ndarray] = {}
        self._load_templates()

    def _load_templates(self):
        template_files = {
            "waypoint": "waypoint_minimap_icon.png",
        }
        for name, filename in template_files.items():
            path = TEMPLATE_DIR / filename
            if path.exists():
                img = cv2.imread(str(path), cv2.IMREAD_COLOR)
                if img is not None:
                    self._templates[name] = img
                    logger.debug(f"Map template loaded: {name}")

    def find_target(self, frame: np.ndarray, target: str,
                    threshold: float = 0.7) -> tuple[int, int] | None:
        """오버레이 맵에서 목표를 템플릿 매칭으로 찾아 화면 좌표를 반환"""
        template = self._templates.get(target)
        if template is None:
            return None

        gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray_tmpl = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)

        result = cv2.matchTemplate(gray_frame, gray_tmpl, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)

        if max_val >= threshold:
            h, w = template.shape[:2]
            cx = max_loc[0] + w // 2
            cy = max_loc[1] + h // 2
            logger.debug(f"Map target '{target}' found at ({cx},{cy}) conf={max_val:.3f}")
            return (cx, cy)

        return None

    def find_waypoint(self, frame: np.ndarray) -> tuple[int, int] | None:
        return self.find_target(frame, "waypoint", threshold=0.7)

    def get_direction_to(self, target_pos: tuple[int, int]) -> tuple[int, int]:
        """목표까지의 방향 벡터 (플레이어 기준 상대 좌표)"""
        dx = target_pos[0] - PLAYER_SCREEN_POS[0]
        dy = target_pos[1] - PLAYER_SCREEN_POS[1]
        return (dx, dy)

    def get_click_pos_toward(self, target_pos: tuple[int, int],
                             max_distance: int = 300) -> tuple[int, int]:
        """목표 방향으로 클릭할 화면 좌표 (최대 거리 제한)"""
        dx, dy = self.get_direction_to(target_pos)
        dist = max(1, (dx ** 2 + dy ** 2) ** 0.5)

        if dist <= max_distance:
            return target_pos

        # 최대 거리로 제한
        ratio = max_distance / dist
        click_x = int(PLAYER_SCREEN_POS[0] + dx * ratio)
        click_y = int(PLAYER_SCREEN_POS[1] + dy * ratio)
        return (click_x, click_y)

    def is_target_nearby(self, target_pos: tuple[int, int],
                         threshold: int = 80) -> bool:
        """목표가 플레이어 근처인지 확인"""
        dx, dy = self.get_direction_to(target_pos)
        dist = (dx ** 2 + dy ** 2) ** 0.5
        return dist < threshold

    def detect_walkable_direction(self, frame: np.ndarray) -> list[tuple[int, int]]:
        """시안 타일(이동 가능 영역)을 분석하여 이동 가능한 방향 반환"""
        hsv = cv2.cvtColor(frame[0:830, :], cv2.COLOR_BGR2HSV)
        cyan = cv2.inRange(hsv, np.array([85, 60, 100]), np.array([115, 255, 255]))

        # 4방향 영역별 시안 픽셀 밀도 측정
        py, px = PLAYER_SCREEN_POS[1], PLAYER_SCREEN_POS[0]
        directions = []

        regions = {
            "up": cyan[max(0, py - 300):py, px - 200:px + 200],
            "down": cyan[py:min(830, py + 300), px - 200:px + 200],
            "left": cyan[py - 200:py + 200, max(0, px - 400):px],
            "right": cyan[py - 200:py + 200, px:min(1920, px + 400)],
        }

        direction_vectors = {
            "up": (960, 300),
            "down": (960, 750),
            "left": (600, 530),
            "right": (1320, 530),
        }

        for name, region in regions.items():
            if region.size > 0:
                density = cv2.countNonZero(region) / region.size
                if density > 0.02:
                    directions.append(direction_vectors[name])

        return directions

    def detect_map_exit(self, frame: np.ndarray) -> tuple[int, int] | None:
        """맵 출구/입구를 감지 (시안 타일이 한 방향으로 집중된 곳)"""
        hsv = cv2.cvtColor(frame[0:830, :], cv2.COLOR_BGR2HSV)
        cyan = cv2.inRange(hsv, np.array([85, 60, 100]), np.array([115, 255, 255]))

        # 시안 영역의 무게중심이 플레이어에서 먼 곳 = 출구 방향
        coords = np.where(cyan > 0)
        if len(coords[0]) < 100:
            return None

        center_y = int(coords[0].mean())
        center_x = int(coords[1].mean())

        # 플레이어에서 너무 가까우면 출구가 아님
        dx = center_x - PLAYER_SCREEN_POS[0]
        dy = center_y - PLAYER_SCREEN_POS[1]
        dist = (dx ** 2 + dy ** 2) ** 0.5

        if dist > 50:
            return (center_x, center_y)
        return None
