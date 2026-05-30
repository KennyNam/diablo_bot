import math
import random

from loguru import logger

from src.core.game_controller import GameController
from src.navigation.minimap import MinimapAnalyzer


class Pathfinder:
    def __init__(self, controller: GameController, minimap: MinimapAnalyzer):
        self._controller = controller
        self._minimap = minimap
        self._stuck_counter = 0
        self._last_positions: list[tuple[int, int]] = []

    def move_to_minimap_target(self, frame, target_mm: tuple[int, int]):
        screen_pos = self._minimap.minimap_to_screen(target_mm)
        self._controller.click(*screen_pos)

    def teleport_to_minimap_target(self, frame, target_mm: tuple[int, int]):
        screen_pos = self._minimap.minimap_to_screen(target_mm)
        self._controller.teleport_to(*screen_pos)

    def navigate_to_exit(self, frame) -> bool:
        minimap = self._minimap.extract_minimap(frame)
        exits = self._minimap.detect_exits(minimap)

        if not exits:
            self._explore(frame)
            return False

        target = exits[0]
        self.teleport_to_minimap_target(frame, target)
        return True

    def navigate_to_waypoint(self, frame) -> bool:
        minimap = self._minimap.extract_minimap(frame)
        wp = self._minimap.detect_waypoint(minimap)

        if wp is None:
            self._explore(frame)
            return False

        self.teleport_to_minimap_target(frame, wp)
        return True

    def _explore(self, frame):
        minimap = self._minimap.extract_minimap(frame)
        pos = self._minimap.detect_player_position(minimap)

        if pos and self._is_stuck(pos):
            self._unstuck(frame)
            return

        # Move in a spiral-like pattern to explore
        angle = random.uniform(0, 2 * math.pi)
        distance = random.uniform(100, 300)
        target_x = 960 + int(math.cos(angle) * distance)
        target_y = 540 + int(math.sin(angle) * distance)
        target_x = max(100, min(1820, target_x))
        target_y = max(100, min(980, target_y))

        self._controller.teleport_to(target_x, target_y)

    def _is_stuck(self, pos: tuple[int, int]) -> bool:
        self._last_positions.append(pos)
        if len(self._last_positions) > 10:
            self._last_positions.pop(0)

        if len(self._last_positions) < 5:
            return False

        recent = self._last_positions[-5:]
        avg_x = sum(p[0] for p in recent) / len(recent)
        avg_y = sum(p[1] for p in recent) / len(recent)

        max_dist = max(
            ((p[0] - avg_x) ** 2 + (p[1] - avg_y) ** 2) ** 0.5
            for p in recent
        )

        if max_dist < 5:
            self._stuck_counter += 1
            if self._stuck_counter > 3:
                logger.warning("Player appears stuck")
                return True
        else:
            self._stuck_counter = 0

        return False

    def _unstuck(self, frame):
        logger.info("Attempting to unstick player")
        self._last_positions.clear()
        self._stuck_counter = 0

        for _ in range(3):
            angle = random.uniform(0, 2 * math.pi)
            x = 960 + int(math.cos(angle) * 400)
            y = 540 + int(math.sin(angle) * 400)
            self._controller.teleport_to(
                max(100, min(1820, x)),
                max(100, min(980, y)),
            )
