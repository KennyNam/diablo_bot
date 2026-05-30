import time

from loguru import logger

from src.core.game_controller import GameController
from src.vision.template_matcher import TemplateMatcher


# NPC positions by act (approximate screen positions when near them)
TOWN_NPCS = {
    "act1": {
        "akara": "npc_akara",
        "charsi": "npc_charsi",
        "cain": "npc_cain_a1",
        "stash": "stash_a1",
        "waypoint": "wp_a1",
    },
    "act2": {
        "fara": "npc_fara",
        "drognan": "npc_drognan",
        "cain": "npc_cain_a2",
        "stash": "stash_a2",
        "waypoint": "wp_a2",
    },
    "act3": {
        "hratli": "npc_hratli",
        "ormus": "npc_ormus",
        "cain": "npc_cain_a3",
        "stash": "stash_a3",
        "waypoint": "wp_a3",
    },
    "act4": {
        "halbu": "npc_halbu",
        "cain": "npc_cain_a4",
        "stash": "stash_a4",
        "waypoint": "wp_a4",
    },
    "act5": {
        "larzuk": "npc_larzuk",
        "qual_kehk": "npc_qual_kehk",
        "cain": "npc_cain_a5",
        "stash": "stash_a5",
        "waypoint": "wp_a5",
    },
}


class TownManager:
    def __init__(self, controller: GameController, matcher: TemplateMatcher,
                 settings: dict):
        self._controller = controller
        self._matcher = matcher
        self._settings = settings
        self._current_act = "act1"

    @property
    def current_act(self) -> str:
        return self._current_act

    def detect_act(self, frame) -> str:
        for act in ["act1", "act2", "act3", "act4", "act5"]:
            templates = TOWN_NPCS[act]
            for npc_template in templates.values():
                if self._matcher.match_template(frame, npc_template):
                    self._current_act = act
                    return act
        return self._current_act

    def needs_repair(self, frame) -> bool:
        result = self._matcher.match_template(frame, "repair_icon")
        return result is not None

    def repair(self, frame):
        logger.info("Repairing equipment")
        act = self.detect_act(frame)
        smith_templates = {
            "act1": "npc_charsi",
            "act2": "npc_fara",
            "act3": "npc_hratli",
            "act4": "npc_halbu",
            "act5": "npc_larzuk",
        }

        smith = self._matcher.match_template(frame, smith_templates[act])
        if smith:
            self._controller.interact_npc(*smith.center)
            time.sleep(0.5)
            # Click "Trade and Repair"
            trade_btn = self._matcher.match_template(frame, "trade_repair_btn")
            if trade_btn:
                self._controller.click(*trade_btn.center)
                time.sleep(0.3)
                # Click "Repair All"
                repair_btn = self._matcher.match_template(frame, "repair_all_btn")
                if repair_btn:
                    self._controller.click(*repair_btn.center)
                    time.sleep(0.3)

            self._controller.close_all_panels()

    def stash_items(self, frame):
        logger.info("Stashing items")
        act = self.detect_act(frame)
        stash_template = TOWN_NPCS[act]["stash"]

        stash = self._matcher.match_template(frame, stash_template)
        if stash:
            self._controller.interact_npc(*stash.center)
            time.sleep(0.5)
            # TODO: Implement intelligent stashing logic
            self._controller.close_all_panels()

    def buy_potions(self, frame):
        logger.info("Buying potions")
        act = self.detect_act(frame)
        vendor_templates = {
            "act1": "npc_akara",
            "act2": "npc_drognan",
            "act3": "npc_ormus",
            "act4": "npc_jamella",
            "act5": "npc_malah",
        }

        vendor_template = vendor_templates.get(act)
        if not vendor_template:
            return

        vendor = self._matcher.match_template(frame, vendor_template)
        if vendor:
            self._controller.interact_npc(*vendor.center)
            time.sleep(0.5)
            trade_btn = self._matcher.match_template(frame, "trade_btn")
            if trade_btn:
                self._controller.click(*trade_btn.center)
                time.sleep(0.3)
                # TODO: Buy potions to fill belt
            self._controller.close_all_panels()

    def use_waypoint(self, frame, destination: str):
        act = self.detect_act(frame)
        wp_template = TOWN_NPCS[act]["waypoint"]

        wp = self._matcher.match_template(frame, wp_template)
        if wp:
            self._controller.interact_npc(*wp.center)
            time.sleep(0.5)
            dest = self._matcher.match_template(frame, f"wp_{destination}")
            if dest:
                self._controller.click(*dest.center)
                time.sleep(1.0)

    def prepare_for_run(self, frame):
        self.detect_act(frame)
        self.buy_potions(frame)
