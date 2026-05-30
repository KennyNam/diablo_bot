import numpy as np
from loguru import logger

from src.core.game_controller import GameController
from src.vision.template_matcher import TemplateMatcher

# Inventory grid region on 1920x1080
INVENTORY_REGION = (1103, 418, 390, 290)
INVENTORY_COLS = 10
INVENTORY_ROWS = 4
CELL_SIZE = 29


class InventoryManager:
    def __init__(self, controller: GameController, matcher: TemplateMatcher):
        self._controller = controller
        self._matcher = matcher

    def is_full(self, frame: np.ndarray) -> bool:
        result = self._matcher.match_template(frame, "inventory_full")
        if result:
            logger.info("Inventory is full")
            return True

        # Alternative: open inventory and count empty slots
        return False

    def count_empty_slots(self, frame: np.ndarray) -> int:
        x, y, w, h = INVENTORY_REGION
        inv_region = frame[y:y+h, x:x+w]

        # Count dark/empty cells
        gray = __import__("cv2").cvtColor(inv_region, __import__("cv2").COLOR_BGR2GRAY)
        empty = 0
        for row in range(INVENTORY_ROWS):
            for col in range(INVENTORY_COLS):
                cx = col * CELL_SIZE + CELL_SIZE // 2
                cy = row * CELL_SIZE + CELL_SIZE // 2
                if cy < gray.shape[0] and cx < gray.shape[1]:
                    if gray[cy, cx] < 50:  # Dark pixel = empty slot
                        empty += 1

        return empty

    def identify_item(self, frame: np.ndarray, slot_x: int, slot_y: int):
        """Hover over item to identify it (Cain)"""
        screen_x = INVENTORY_REGION[0] + slot_x * CELL_SIZE + CELL_SIZE // 2
        screen_y = INVENTORY_REGION[1] + slot_y * CELL_SIZE + CELL_SIZE // 2
        self._controller.move_mouse(screen_x, screen_y)

    def drop_item(self, slot_x: int, slot_y: int):
        screen_x = INVENTORY_REGION[0] + slot_x * CELL_SIZE + CELL_SIZE // 2
        screen_y = INVENTORY_REGION[1] + slot_y * CELL_SIZE + CELL_SIZE // 2
        self._controller.click(screen_x, screen_y)
