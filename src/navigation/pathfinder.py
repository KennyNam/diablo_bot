import time

from loguru import logger

from src.core.game_controller import GameController
from src.navigation.minimap import OverlayMapAnalyzer


class Pathfinder:
    """
    오버레이 맵 기반 경로 탐색.

    1. 맵에서 목표(워프포인트, 출구 등)를 템플릿 매칭으로 감지
    2. 플레이어 기준 방향/거리 계산
    3. 텔레포트 또는 걸어서 이동
    4. 가까이 가면 화면에서 직접 클릭
    """

    def __init__(self, controller: GameController, map_analyzer: OverlayMapAnalyzer):
        self._controller = controller
        self._map = map_analyzer
        self._stuck_count = 0
        self._last_target_pos = None

    def move_to_waypoint(self, frame) -> str:
        """워프포인트를 찾아 이동. 반환: 'reached', 'moving', 'not_found'"""
        wp_pos = self._map.find_waypoint(frame)
        if wp_pos is None:
            logger.debug("Waypoint not visible on map")
            return "not_found"

        if self._map.is_target_nearby(wp_pos, threshold=60):
            logger.info(f"Waypoint nearby at {wp_pos}, clicking")
            self._controller.click(*wp_pos)
            time.sleep(1.5)
            return "reached"

        # 워프포인트 방향으로 텔레포트
        click_pos = self._map.get_click_pos_toward(wp_pos, max_distance=250)
        logger.debug(f"Teleporting toward waypoint: {wp_pos} -> click {click_pos}")
        self._controller.teleport_to(*click_pos)
        time.sleep(0.5)
        return "moving"

    def move_to_exit(self, frame) -> str:
        """맵 출구/통로 방향으로 이동. 반환: 'moving', 'not_found'"""
        exit_pos = self._map.detect_map_exit(frame)
        if exit_pos is None:
            return "not_found"

        click_pos = self._map.get_click_pos_toward(exit_pos, max_distance=300)
        logger.debug(f"Moving toward exit: {exit_pos} -> click {click_pos}")
        self._controller.teleport_to(*click_pos)
        time.sleep(0.5)
        return "moving"

    def explore(self, frame) -> str:
        """이동 가능한 방향으로 탐색"""
        directions = self._map.detect_walkable_direction(frame)
        if not directions:
            logger.warning("No walkable direction found")
            return "stuck"

        # 이전과 다른 방향 선택
        target = directions[0]
        if self._last_target_pos and len(directions) > 1:
            for d in directions:
                if d != self._last_target_pos:
                    target = d
                    break

        self._last_target_pos = target
        logger.debug(f"Exploring toward {target}")
        self._controller.teleport_to(*target)
        time.sleep(0.5)
        return "moving"

    def move_to_target(self, frame, target_name: str) -> str:
        """맵에서 지정된 이름의 템플릿을 찾아 이동"""
        target_pos = self._map.find_target(frame, target_name)
        if target_pos is None:
            return "not_found"

        if self._map.is_target_nearby(target_pos, threshold=60):
            self._controller.click(*target_pos)
            time.sleep(1.0)
            return "reached"

        click_pos = self._map.get_click_pos_toward(target_pos, max_distance=250)
        self._controller.teleport_to(*click_pos)
        time.sleep(0.5)
        return "moving"
