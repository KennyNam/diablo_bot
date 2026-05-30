import time

import numpy as np
from loguru import logger

from src.routes.base_route import BaseRoute


class MephistoRoute(BaseRoute):
    """
    메피스토 파밍 루트:
    1. Act 3 마을 → 워프: Durance of Hate Level 2
    2. Durance Level 2 → Level 3 출구 탐색 (텔레포트)
    3. Durance Level 3 → 메피스토 전투
    4. (모트 트릭: 강 건너편에서 원거리 공격 가능)
    """

    @property
    def name(self) -> str:
        return "mephisto"

    @property
    def act(self) -> str:
        return "act3"

    @property
    def waypoint_destination(self) -> str:
        return "durance_of_hate_level_2"

    def navigate(self, frame: np.ndarray) -> str:
        if self._step == 0:
            return self._step_waypoint(frame)
        elif self._step == 1:
            return self._step_find_durance3(frame)
        elif self._step == 2:
            return self._step_find_boss(frame)

        return "error"

    def _step_waypoint(self, frame: np.ndarray) -> str:
        logger.info("Mephisto: Using waypoint to Durance Level 2")
        self._character.pre_buff()

        wp = self._matcher.match_template(frame, "wp_a3")
        if wp:
            self._controller.interact_npc(*wp.center)
            time.sleep(0.5)
            dest = self._matcher.match_template(frame, "wp_durance_2")
            if dest:
                self._controller.click(*dest.center)
                time.sleep(1.5)
                self._step = 1
                return "navigating"

        self._pathfinder.navigate_to_waypoint(frame)
        return "navigating"

    def _step_find_durance3(self, frame: np.ndarray) -> str:
        logger.debug("Mephisto: Searching for Durance Level 3 entrance")

        entrance = self._matcher.match_template(frame, "durance_entrance")
        if entrance:
            self._controller.teleport_to(*entrance.center)
            time.sleep(0.3)
            self._controller.click(*entrance.center)
            time.sleep(1.5)
            self._step = 2
            return "navigating"

        # Durance Level 2 strategy: teleport along the map edges
        # The entrance to Level 3 is typically connected to a tile pattern
        if self._character.has_teleport:
            self._pathfinder.navigate_to_exit(frame)

        return "navigating"

    def _step_find_boss(self, frame: np.ndarray) -> str:
        logger.debug("Mephisto: Approaching Mephisto")

        boss_hp = self._matcher.match_template(frame, "boss_hp_bar")
        if boss_hp:
            # Position for moat trick if sorceress
            if self._character.name == "Sorceress":
                self._position_for_moat_trick(frame)
            self._step = 0
            return "boss_found"

        # Teleport towards center of Durance Level 3
        if self._character.has_teleport:
            # Mephisto is always at the center of the map
            self._controller.teleport_to(960, 400)
            time.sleep(0.3)

        return "navigating"

    def _position_for_moat_trick(self, frame: np.ndarray):
        """
        모트 트릭: 메피스토와 강(moat) 사이에 위치하여
        메피스토가 접근하지 못하게 하면서 원거리 공격
        """
        logger.info("Positioning for moat trick")
        # Move to the safe spot across the moat
        # The exact position depends on the specific map layout
        # Typically north-west of Mephisto's position
        self._controller.teleport_to(750, 350)
        time.sleep(0.5)
