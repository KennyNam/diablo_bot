from abc import ABC, abstractmethod

import numpy as np

from src.core.game_controller import GameController
from src.vision.template_matcher import TemplateMatcher
from src.characters.base_character import BaseCharacter
from src.navigation.minimap import MinimapAnalyzer
from src.navigation.pathfinder import Pathfinder


class BaseRoute(ABC):
    def __init__(self, controller: GameController, matcher: TemplateMatcher,
                 character: BaseCharacter, settings: dict):
        self._controller = controller
        self._matcher = matcher
        self._character = character
        self._settings = settings
        self._minimap = MinimapAnalyzer()
        self._pathfinder = Pathfinder(controller, self._minimap)
        self._step = 0

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @property
    @abstractmethod
    def act(self) -> str:
        pass

    @property
    @abstractmethod
    def waypoint_destination(self) -> str:
        pass

    @abstractmethod
    def navigate(self, frame: np.ndarray) -> str:
        pass

    def reset(self):
        self._step = 0
