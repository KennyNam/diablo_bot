import time
import keyboard
from loguru import logger

from src.config import load_settings
from src.core.state_machine import StateMachine, BotState
from src.core.game_controller import GameController
from src.vision.screen_capture import ScreenCapture
from src.vision.template_matcher import TemplateMatcher
from src.combat.combat_manager import CombatManager
from src.combat.potion_manager import PotionManager
from src.navigation.town import TownManager
from src.items.item_detector import ItemDetector
from src.items.item_filter import ItemFilter
from src.items.inventory_manager import InventoryManager
from src.characters import create_character
from src.routes import create_route
from src.data.db.database import Database
from src.utils.logger import setup_logger


class Bot:
    def __init__(self):
        self._settings = load_settings()
        setup_logger(self._settings)

        self._state_machine = StateMachine()
        self._screen = ScreenCapture(self._settings)
        self._matcher = TemplateMatcher()
        self._controller = GameController(self._settings)
        self._db = Database()
        self._item_detector = ItemDetector(self._settings)
        self._item_filter = ItemFilter(self._settings)
        self._inventory = InventoryManager(self._controller, self._matcher)
        self._potion_mgr = PotionManager(self._controller, self._settings)
        self._town = TownManager(self._controller, self._matcher, self._settings)

        char_class = self._settings["character"]["class"]
        build = self._settings["character"]["build"]
        self._character = create_character(char_class, build, self._controller, self._settings)

        route_name = self._settings["route"]["selected"]
        self._route = create_route(
            route_name, self._controller, self._matcher,
            self._character, self._settings,
        )

        self._combat = CombatManager(
            self._character, self._potion_mgr, self._controller, self._settings,
        )

        self._running = False
        self._run_count = 0
        self._death_count = 0

        stop_key = self._settings["bot"]["hotkey_stop"]
        keyboard.add_hotkey(stop_key, self.stop)

    def start(self):
        logger.info("Bot starting...")
        self._running = True

        # 게임 창 포커스 + 오버레이 맵 활성화
        self._controller.focus_game_window()
        self._controller.ensure_overlay_map(self._screen)
        self._character.pre_buff()

        self._state_machine.transition(BotState.IN_TOWN)

        try:
            while self._running:
                self._loop()
        except KeyboardInterrupt:
            logger.info("Bot interrupted by user")
        finally:
            self._cleanup()

    def stop(self):
        logger.info("Bot stopping...")
        self._running = False
        self._state_machine.force_state(BotState.STOPPED)

    def _loop(self):
        frame = self._screen.grab()
        if frame is None:
            time.sleep(0.1)
            return

        state = self._state_machine.state

        if state == BotState.IN_TOWN:
            self._handle_town(frame)
        elif state == BotState.NAVIGATING:
            self._handle_navigation(frame)
        elif state == BotState.FIGHTING:
            self._handle_fighting(frame)
        elif state == BotState.LOOTING:
            self._handle_looting(frame)
        elif state == BotState.RETURNING_TO_TOWN:
            self._handle_return_to_town(frame)
        elif state == BotState.DEAD:
            self._handle_death(frame)
        elif state == BotState.REPAIRING:
            self._handle_repair(frame)
        elif state == BotState.STASHING:
            self._handle_stash(frame)
        elif state == BotState.EXITING_GAME:
            self._handle_exit_game(frame)
        elif state == BotState.CREATING_GAME:
            self._handle_create_game(frame)
        elif state == BotState.LOADING:
            self._handle_loading(frame)

        self._potion_mgr.check_and_use(frame)

    def _handle_town(self, frame):
        if self._inventory.is_full(frame):
            self._state_machine.transition(BotState.STASHING)
            return

        if self._town.needs_repair(frame):
            self._state_machine.transition(BotState.REPAIRING)
            return

        self._town.prepare_for_run(frame)
        self._state_machine.transition(BotState.NAVIGATING)

    def _handle_navigation(self, frame):
        result = self._route.navigate(frame)

        if result == "boss_found":
            self._state_machine.transition(BotState.FIGHTING)
        elif result == "error":
            self._state_machine.transition(BotState.RETURNING_TO_TOWN)

    def _handle_fighting(self, frame):
        result = self._combat.fight(frame)

        if result == "boss_dead":
            self._state_machine.transition(BotState.LOOTING)
        elif result == "player_dead":
            self._state_machine.transition(BotState.DEAD)
        elif result == "low_hp":
            self._state_machine.transition(BotState.RETURNING_TO_TOWN)

    def _handle_looting(self, frame):
        items = self._item_detector.detect(frame)
        filtered = self._item_filter.filter(items)

        for item in filtered:
            self._controller.click(item.x, item.y)
            time.sleep(0.3)
            self._db.log_item_drop(item, self._route.name, self._run_count)
            logger.info(f"Picked up: {item.name} ({item.quality})")

        self._run_count += 1
        logger.info(f"Run #{self._run_count} completed")
        self._db.log_run(self._route.name, self._run_count)

        self._state_machine.transition(BotState.RETURNING_TO_TOWN)

    def _handle_return_to_town(self, frame):
        self._controller.use_town_portal()
        time.sleep(2.0)
        self._state_machine.transition(BotState.EXITING_GAME)

    def _handle_death(self, frame):
        self._death_count += 1
        max_deaths = self._settings["bot"]["max_consecutive_deaths"]
        logger.warning(f"Death #{self._death_count}/{max_deaths}")

        if self._death_count >= max_deaths:
            logger.error("Max deaths reached, stopping bot")
            self.stop()
            return

        time.sleep(2.0)
        self._state_machine.transition(BotState.EXITING_GAME)

    def _handle_repair(self, frame):
        self._town.repair(frame)
        self._state_machine.transition(BotState.IN_TOWN)

    def _handle_stash(self, frame):
        self._town.stash_items(frame)
        self._state_machine.transition(BotState.IN_TOWN)

    def _handle_exit_game(self, frame):
        self._controller.exit_game()
        time.sleep(1.5)
        self._death_count = 0
        self._state_machine.transition(BotState.CREATING_GAME)

    def _handle_create_game(self, frame):
        self._controller.create_game()
        time.sleep(1.0)
        self._state_machine.transition(BotState.LOADING)

    def _handle_loading(self, frame):
        if self._matcher.match_template(frame, "loading_screen"):
            time.sleep(0.5)
        else:
            # 새 게임 진입 후 오버레이 맵 재활성화 + 프리버프
            self._controller.ensure_overlay_map(self._screen)
            self._character.pre_buff()
            self._state_machine.transition(BotState.IN_TOWN)

    def _cleanup(self):
        self._screen.stop()
        self._db.close()
        logger.info(f"Bot stopped. Total runs: {self._run_count}")
