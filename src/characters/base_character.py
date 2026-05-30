from abc import ABC, abstractmethod

import numpy as np

from src.core.game_controller import GameController
from src.combat.skill_handler import SkillHandler


class BaseCharacter(ABC):
    def __init__(self, build: str, controller: GameController, settings: dict):
        self.build = build
        self._controller = controller
        self._settings = settings
        self._skill_handler = SkillHandler(controller, settings)
        self._has_teleport = False
        self._setup_skills()

    @property
    def name(self) -> str:
        return self.__class__.__name__

    @property
    def has_teleport(self) -> bool:
        return self._has_teleport

    @abstractmethod
    def _setup_skills(self):
        pass

    @abstractmethod
    def execute_combat(self, frame: np.ndarray) -> str:
        pass

    @abstractmethod
    def pre_buff(self):
        pass

    def teleport(self, x: int, y: int):
        if self._has_teleport:
            self._skill_handler.use_skill("teleport", x, y)
