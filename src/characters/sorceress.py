import time

import cv2
import numpy as np
from loguru import logger

from src.characters.base_character import BaseCharacter
from src.core.game_controller import GameController


class Sorceress(BaseCharacter):
    def __init__(self, build: str, controller: GameController, settings: dict):
        super().__init__(build, controller, settings)
        self._has_teleport = True

    def _setup_skills(self):
        bindings = self._settings["character"]["skill_bindings"]

        if self.build == "blizzard":
            self._skill_handler.register_skill("teleport", bindings.get("skill_1", "f1"))
            self._skill_handler.register_skill("blizzard", bindings.get("skill_2", "f2"), cooldown=1.8)
            self._skill_handler.register_skill("static_field", bindings.get("skill_3", "f3"))
            self._skill_handler.register_skill("frozen_armor", bindings.get("skill_4", "f4"))
            self._skill_handler.register_skill("glacial_spike", bindings.get("skill_5", "f5"))
        elif self.build == "lightning":
            self._skill_handler.register_skill("teleport", bindings.get("skill_1", "f1"))
            self._skill_handler.register_skill("lightning", bindings.get("skill_2", "f2"))
            self._skill_handler.register_skill("static_field", bindings.get("skill_3", "f3"))
            self._skill_handler.register_skill("energy_shield", bindings.get("skill_4", "f4"))
            self._skill_handler.register_skill("chain_lightning", bindings.get("skill_5", "f5"))
        elif self.build == "fireball":
            self._skill_handler.register_skill("teleport", bindings.get("skill_1", "f1"))
            self._skill_handler.register_skill("fireball", bindings.get("skill_2", "f2"))
            self._skill_handler.register_skill("static_field", bindings.get("skill_3", "f3"))
            self._skill_handler.register_skill("frozen_armor", bindings.get("skill_4", "f4"))
            self._skill_handler.register_skill("meteor", bindings.get("skill_5", "f5"), cooldown=2.0)

    def pre_buff(self):
        logger.info("Sorceress pre-buff")
        if self.build in ("blizzard", "fireball"):
            self._skill_handler.cast_on_self("frozen_armor")
            time.sleep(0.3)
        elif self.build == "lightning":
            self._skill_handler.cast_on_self("energy_shield")
            time.sleep(0.3)

    def execute_combat(self, frame: np.ndarray) -> str:
        # Check if boss HP bar is visible
        if self._is_boss_dead(frame):
            return "boss_dead"

        boss_pos = self._find_boss_position(frame)

        if boss_pos:
            bx, by = boss_pos
            # Use static field first to cut boss HP
            self._skill_handler.use_skill("static_field", bx, by)
            time.sleep(0.3)

            # Use main damage skill
            if self.build == "blizzard":
                self._skill_handler.use_skill("blizzard", bx, by)
                time.sleep(0.2)
                # Use glacial spike for freeze while blizzard on cooldown
                self._skill_handler.use_skill("glacial_spike", bx, by)
            elif self.build == "lightning":
                self._skill_handler.use_skill("lightning", bx, by)
            elif self.build == "fireball":
                self._skill_handler.use_skill("fireball", bx, by)
                self._skill_handler.use_skill("meteor", bx, by)
        else:
            # No boss found, cast at screen center area
            self._cast_area_damage(960, 540)

        return "fighting"

    def _cast_area_damage(self, x: int, y: int):
        if self.build == "blizzard":
            self._skill_handler.use_skill("blizzard", x, y)
        elif self.build == "lightning":
            self._skill_handler.use_skill("chain_lightning", x, y)
        elif self.build == "fireball":
            self._skill_handler.use_skill("fireball", x, y)

    def _find_boss_position(self, frame: np.ndarray) -> tuple[int, int] | None:
        # Look for boss HP bar or unique monster name color
        # Boss HP bar is typically at top-center of screen
        hp_bar_region = frame[20:50, 600:1320]
        hsv = cv2.cvtColor(hp_bar_region, cv2.COLOR_BGR2HSV)

        # Boss HP bar is red
        lower = np.array([0, 100, 100])
        upper = np.array([10, 255, 255])
        mask = cv2.inRange(hsv, lower, upper)

        if cv2.countNonZero(mask) > 100:
            # Boss is alive, target center of screen (boss is usually near center)
            return (960, 540)

        return None

    def _is_boss_dead(self, frame: np.ndarray) -> bool:
        # If boss HP bar disappears, boss is dead
        hp_bar_region = frame[20:50, 600:1320]
        hsv = cv2.cvtColor(hp_bar_region, cv2.COLOR_BGR2HSV)

        lower = np.array([0, 100, 100])
        upper = np.array([10, 255, 255])
        mask = cv2.inRange(hsv, lower, upper)

        return cv2.countNonZero(mask) < 50
