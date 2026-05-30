import time

import numpy as np
from loguru import logger

from src.routes.base_route import BaseRoute


class AndarielRoute(BaseRoute):
    """
    안다리엘 파밍 루트:
    1. Act 1 마을 → 워프: Catacombs Level 2
    2. Catacombs Level 2 → Level 3 출구 탐색
    3. Catacombs Level 3 → Level 4 출구 탐색
    4. Catacombs Level 4 → 안다리엘 방 진입 → 전투
    """

    @property
    def name(self) -> str:
        return "andariel"

    @property
    def act(self) -> str:
        return "act1"

    @property
    def waypoint_destination(self) -> str:
        return "catacombs_level_2"

    def navigate(self, frame: np.ndarray) -> str:
        if self._step == 0:
            return self._step_waypoint(frame)
        elif self._step == 1:
            return self._step_find_cata3(frame)
        elif self._step == 2:
            return self._step_find_cata4(frame)
        elif self._step == 3:
            return self._step_find_boss(frame)

        return "error"

    def _step_waypoint(self, frame: np.ndarray) -> str:
        logger.info("Andariel: Using waypoint to Catacombs Level 2")
        self._character.pre_buff()
        # Navigate to waypoint and teleport to Catacombs Level 2
        wp = self._matcher.match_template(frame, "wp_a1")
        if wp:
            self._controller.interact_npc(*wp.center)
            time.sleep(0.5)
            dest = self._matcher.match_template(frame, "wp_catacombs_2")
            if dest:
                self._controller.click(*dest.center)
                time.sleep(1.5)
                self._step = 1
                return "navigating"

        # If no waypoint found, try to walk to it
        self._pathfinder.navigate_to_waypoint(frame)
        return "navigating"

    def _step_find_cata3(self, frame: np.ndarray) -> str:
        logger.debug("Andariel: Searching for Catacombs Level 3 entrance")
        # Look for level entrance on minimap or screen
        entrance = self._matcher.match_template(frame, "catacombs_entrance")
        if entrance:
            self._controller.teleport_to(*entrance.center)
            time.sleep(0.3)
            self._controller.click(*entrance.center)
            time.sleep(1.5)
            self._step = 2
            return "navigating"

        # Teleport to explore the map
        if self._character.has_teleport:
            self._pathfinder.navigate_to_exit(frame)
        return "navigating"

    def _step_find_cata4(self, frame: np.ndarray) -> str:
        logger.debug("Andariel: Searching for Catacombs Level 4 entrance")
        entrance = self._matcher.match_template(frame, "catacombs_entrance")
        if entrance:
            self._controller.teleport_to(*entrance.center)
            time.sleep(0.3)
            self._controller.click(*entrance.center)
            time.sleep(1.5)
            self._step = 3
            return "navigating"

        if self._character.has_teleport:
            self._pathfinder.navigate_to_exit(frame)
        return "navigating"

    def _step_find_boss(self, frame: np.ndarray) -> str:
        logger.debug("Andariel: Searching for Andariel")
        # Check if boss HP bar is visible
        boss_hp = self._matcher.match_template(frame, "boss_hp_bar")
        if boss_hp:
            self._step = 0
            return "boss_found"

        # Andariel is typically in the center of the large room
        # Teleport around to find her
        if self._character.has_teleport:
            minimap = self._minimap.extract_minimap(frame)
            exits = self._minimap.detect_exits(minimap)
            if exits:
                self._pathfinder.teleport_to_minimap_target(frame, exits[0])
            else:
                self._pathfinder._explore(frame)

        return "navigating"
