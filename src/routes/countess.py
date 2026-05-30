import time

import numpy as np
from loguru import logger

from src.routes.base_route import BaseRoute


class CountessRoute(BaseRoute):
    """
    카운테스 파밍 루트:
    1. Act 1 마을 → 워프: Black Marsh
    2. Black Marsh → Forgotten Tower 입구 탐색
    3. Tower Cellar Level 1~4 → 각 층 출구 탐색
    4. Tower Cellar Level 5 → 카운테스 전투
    """

    @property
    def name(self) -> str:
        return "countess"

    @property
    def act(self) -> str:
        return "act1"

    @property
    def waypoint_destination(self) -> str:
        return "black_marsh"

    def navigate(self, frame: np.ndarray) -> str:
        if self._step == 0:
            return self._step_waypoint(frame)
        elif self._step == 1:
            return self._step_find_tower(frame)
        elif 2 <= self._step <= 5:
            return self._step_descend_tower(frame)
        elif self._step == 6:
            return self._step_find_boss(frame)

        return "error"

    def _step_waypoint(self, frame: np.ndarray) -> str:
        logger.info("Countess: Using waypoint to Black Marsh")
        self._character.pre_buff()

        wp = self._matcher.match_template(frame, "wp_a1")
        if wp:
            self._controller.interact_npc(*wp.center)
            time.sleep(0.5)
            dest = self._matcher.match_template(frame, "wp_black_marsh")
            if dest:
                self._controller.click(*dest.center)
                time.sleep(1.5)
                self._step = 1
                return "navigating"

        self._pathfinder.navigate_to_waypoint(frame)
        return "navigating"

    def _step_find_tower(self, frame: np.ndarray) -> str:
        logger.debug("Countess: Searching for Forgotten Tower entrance")

        entrance = self._matcher.match_template(frame, "forgotten_tower_entrance")
        if entrance:
            self._controller.teleport_to(*entrance.center)
            time.sleep(0.3)
            self._controller.click(*entrance.center)
            time.sleep(1.5)
            self._step = 2
            return "navigating"

        # Forgotten Tower is always in the Black Marsh
        # Teleport in a search pattern
        if self._character.has_teleport:
            self._pathfinder.navigate_to_exit(frame)

        return "navigating"

    def _step_descend_tower(self, frame: np.ndarray) -> str:
        cellar_level = self._step - 1
        logger.debug(f"Countess: Searching for Tower Cellar Level {cellar_level + 1} exit")

        entrance = self._matcher.match_template(frame, "tower_cellar_entrance")
        if entrance:
            self._controller.teleport_to(*entrance.center)
            time.sleep(0.3)
            self._controller.click(*entrance.center)
            time.sleep(1.5)
            self._step += 1
            return "navigating"

        # Tower cellar floors are small - teleport to find exit quickly
        if self._character.has_teleport:
            self._pathfinder.navigate_to_exit(frame)

        return "navigating"

    def _step_find_boss(self, frame: np.ndarray) -> str:
        logger.debug("Countess: Searching for Countess")

        # Countess is in a specific room on Level 5
        boss_hp = self._matcher.match_template(frame, "boss_hp_bar")
        if boss_hp:
            self._step = 0
            return "boss_found"

        # The Countess room has a distinctive fireplace/altar
        room = self._matcher.match_template(frame, "countess_room")
        if room:
            self._controller.teleport_to(*room.center)
            time.sleep(0.5)
            self._step = 0
            return "boss_found"

        if self._character.has_teleport:
            self._pathfinder.navigate_to_exit(frame)

        return "navigating"
