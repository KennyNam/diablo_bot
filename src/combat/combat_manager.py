import time

import numpy as np
from loguru import logger

from src.core.game_controller import GameController
from src.combat.potion_manager import PotionManager


class CombatManager:
    def __init__(self, character, potion_mgr: PotionManager,
                 controller: GameController, settings: dict):
        self._character = character
        self._potion_mgr = potion_mgr
        self._controller = controller
        self._settings = settings
        self._fight_start_time = 0.0
        self._max_fight_time = 60.0

    def fight(self, frame: np.ndarray) -> str:
        if self._fight_start_time == 0:
            self._fight_start_time = time.time()

        # Check if player died
        if self._potion_mgr.is_player_dead(frame):
            self._fight_start_time = 0
            return "player_dead"

        # Check fight timeout
        if (time.time() - self._fight_start_time) > self._max_fight_time:
            logger.warning("Fight timeout")
            self._fight_start_time = 0
            return "low_hp"

        # Delegate combat to character-specific logic
        result = self._character.execute_combat(frame)

        if result == "boss_dead":
            self._fight_start_time = 0
            logger.info("Boss killed")

        return result
