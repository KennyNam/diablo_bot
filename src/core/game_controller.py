import random
import time

import pydirectinput
from loguru import logger


class GameController:
    def __init__(self, settings: dict):
        self._settings = settings
        self._delay_min = settings["bot"]["run_delay_min"]
        self._delay_max = settings["bot"]["run_delay_max"]
        pydirectinput.PAUSE = 0.05

    def _humanize_delay(self, base: float = 0.0):
        delay = base + random.uniform(self._delay_min, self._delay_max) * 0.1
        time.sleep(delay)

    def click(self, x: int, y: int, button: str = "left"):
        self._humanize_delay()
        pydirectinput.moveTo(x, y)
        self._humanize_delay(0.05)
        pydirectinput.click(x, y, button=button)
        logger.debug(f"Click ({button}): ({x}, {y})")

    def right_click(self, x: int, y: int):
        self.click(x, y, button="right")

    def press_key(self, key: str):
        self._humanize_delay()
        pydirectinput.press(key)
        logger.debug(f"Key press: {key}")

    def hold_key(self, key: str, duration: float = 0.1):
        pydirectinput.keyDown(key)
        time.sleep(duration)
        pydirectinput.keyUp(key)

    def move_mouse(self, x: int, y: int):
        pydirectinput.moveTo(x, y)

    def teleport_to(self, x: int, y: int):
        self.right_click(x, y)
        time.sleep(random.uniform(0.15, 0.25))

    def use_skill(self, skill_key: str, x: int | None = None, y: int | None = None):
        self.press_key(skill_key)
        time.sleep(0.05)
        if x is not None and y is not None:
            self.right_click(x, y)

    def use_potion(self, slot: int):
        key_map = {1: "1", 2: "2", 3: "3", 4: "4"}
        key = key_map.get(slot)
        if key:
            self.press_key(key)
            logger.debug(f"Potion slot {slot}")

    def open_inventory(self):
        self.press_key("i")
        time.sleep(0.3)

    def close_all_panels(self):
        self.press_key("escape")
        time.sleep(0.2)

    def interact_npc(self, x: int, y: int):
        self.click(x, y)
        time.sleep(0.8)

    def create_game(self, difficulty: str = "hell"):
        logger.info(f"Creating new game ({difficulty})")
        self.press_key("b")  # create game button
        time.sleep(0.5)

    def exit_game(self):
        logger.info("Exiting game")
        self.press_key("escape")
        time.sleep(0.3)
        # "Save and Exit" button position (approximate center screen)
        self.click(960, 540)
        time.sleep(1.0)

    def use_town_portal(self):
        self.press_key("t")
        time.sleep(0.5)

    def use_waypoint(self, x: int, y: int, destination_index: int):
        self.click(x, y)
        time.sleep(0.5)
        # Click on waypoint destination - will need template matching for exact pos
        logger.info(f"Waypoint destination index: {destination_index}")
