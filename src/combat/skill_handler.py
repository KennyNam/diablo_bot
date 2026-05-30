import time

from loguru import logger

from src.core.game_controller import GameController


class Skill:
    def __init__(self, name: str, key: str, cooldown: float = 0.0,
                 is_left_click: bool = False):
        self.name = name
        self.key = key
        self.cooldown = cooldown
        self.is_left_click = is_left_click
        self.last_used = 0.0

    def is_ready(self) -> bool:
        return (time.time() - self.last_used) >= self.cooldown

    def mark_used(self):
        self.last_used = time.time()


class SkillHandler:
    def __init__(self, controller: GameController, settings: dict):
        self._controller = controller
        self._settings = settings
        self._skills: dict[str, Skill] = {}
        self._current_right_skill: str | None = None
        self._current_left_skill: str | None = None

    def register_skill(self, name: str, key: str, cooldown: float = 0.0,
                       is_left_click: bool = False):
        self._skills[name] = Skill(name, key, cooldown, is_left_click)

    def use_skill(self, name: str, x: int | None = None, y: int | None = None) -> bool:
        skill = self._skills.get(name)
        if skill is None:
            logger.warning(f"Unknown skill: {name}")
            return False

        if not skill.is_ready():
            return False

        # Switch to skill hotkey
        self._controller.press_key(skill.key)
        time.sleep(0.05)

        # Cast at target position
        if x is not None and y is not None:
            if skill.is_left_click:
                self._controller.click(x, y)
            else:
                self._controller.right_click(x, y)
                self._current_right_skill = name
        else:
            # Cast at current mouse position
            if skill.is_left_click:
                self._controller.click(960, 540)
            else:
                self._controller.right_click(960, 540)

        skill.mark_used()
        logger.debug(f"Used skill: {name}")
        return True

    def cast_at_position(self, name: str, x: int, y: int):
        self.use_skill(name, x, y)

    def cast_on_self(self, name: str):
        self.use_skill(name, 960, 540)

    def get_skill(self, name: str) -> Skill | None:
        return self._skills.get(name)
