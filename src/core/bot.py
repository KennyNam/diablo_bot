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

# 캐릭터 선택 화면 좌표 (1920x1080 기준)
# 우측 캐릭터 리스트: x=1540~1900, 각 엔트리 ~80px 높이
CHAR_ENTRY_POSITIONS = {
    0: (1720, 130),   # 첫 번째 캐릭터 클릭 좌표 (center)
    1: (1720, 215),   # 두 번째
    2: (1720, 300),   # 세 번째
    3: (1720, 385),   # 네 번째
}
PLAY_BUTTON_POS = (770, 970)  # "플레이" 버튼

# 난이도 선택 버튼 좌표
DIFFICULTY_POSITIONS = {
    "normal": (960, 437),     # 보통
    "nightmare": (960, 507),  # 악몽
    "hell": (960, 577),       # 지옥
}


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
        self._char_index = self._settings.get("character", {}).get("slot_index", 0)

        stop_key = self._settings["bot"]["hotkey_stop"]
        keyboard.add_hotkey(stop_key, self.stop)

    def start(self):
        logger.info("Bot starting...")
        self._running = True

        # 게임 창 포커스
        self._controller.focus_game_window()

        # 현재 화면 상태를 감지하여 시작 상태 결정
        initial_state = self._detect_initial_state()
        self._state_machine.force_state(initial_state)
        logger.info(f"Initial state: {initial_state.name}")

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

    def _detect_initial_state(self) -> BotState:
        """현재 게임 화면을 분석하여 시작 상태를 결정"""
        for _ in range(5):
            frame = self._screen.grab()
            if frame is None:
                time.sleep(0.5)
                continue

            # 1. 캐릭터 선택 화면 확인 (우측에 캐릭터 리스트가 있는지)
            if self._is_character_select(frame):
                return BotState.CHARACTER_SELECT

            # 2. 인게임 확인 (HP 구슬이 보이는지)
            if self._is_in_game(frame):
                return BotState.IN_TOWN

            time.sleep(0.5)

        logger.warning("Could not detect game state, assuming character select")
        return BotState.CHARACTER_SELECT

    def _is_character_select(self, frame) -> bool:
        """캐릭터 선택 화면인지 확인 - 플레이 버튼 영역 체크"""
        import cv2
        import numpy as np

        # "플레이" 버튼 영역 (하단 중앙)
        btn_region = frame[940:1000, 620:920]
        gray = cv2.cvtColor(btn_region, cv2.COLOR_BGR2GRAY)
        # 플레이 버튼은 밝은 금속 질감 (brightness > 100)
        bright_ratio = np.sum(gray > 100) / gray.size
        return bright_ratio > 0.3

    def _is_in_game(self, frame) -> bool:
        """인게임 상태인지 확인 - HP/MP 구슬 색상 체크"""
        import cv2
        import numpy as np

        hp_roi = frame[870:1060, 380:580]
        hsv = cv2.cvtColor(hp_roi, cv2.COLOR_BGR2HSV)
        r1 = cv2.inRange(hsv, np.array([0, 30, 30]), np.array([10, 255, 255]))
        r2 = cv2.inRange(hsv, np.array([170, 30, 30]), np.array([180, 255, 255]))
        red_ratio = cv2.countNonZero(r1 | r2) / (hp_roi.shape[0] * hp_roi.shape[1])
        return red_ratio > 0.1

    def _loop(self):
        frame = self._screen.grab()
        if frame is None:
            time.sleep(0.1)
            return

        state = self._state_machine.state

        if state == BotState.CHARACTER_SELECT:
            self._handle_character_select(frame)
        elif state == BotState.CREATING_GAME:
            self._handle_create_game(frame)
        elif state == BotState.LOADING:
            self._handle_loading(frame)
        elif state == BotState.IN_TOWN:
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

        # 인게임일 때만 포션 체크
        if state in (BotState.IN_TOWN, BotState.NAVIGATING, BotState.FIGHTING,
                     BotState.LOOTING, BotState.RETURNING_TO_TOWN):
            self._potion_mgr.check_and_use(frame)

    # === 캐릭터 선택 & 게임 생성 ===

    def _handle_character_select(self, frame):
        # 난이도 선택 화면이 떠 있는지 먼저 확인
        if self._is_difficulty_select(frame):
            self._select_difficulty(frame)
            return

        logger.info(f"Selecting character slot #{self._char_index}")

        # 캐릭터 클릭
        pos = CHAR_ENTRY_POSITIONS.get(self._char_index, CHAR_ENTRY_POSITIONS[0])
        self._controller.click(*pos)
        time.sleep(0.5)

        # "플레이" 버튼 클릭
        self._controller.click(*PLAY_BUTTON_POS)
        time.sleep(1.5)

        # 플레이 후 난이도 선택이 나올 수 있으므로 다시 루프

    def _is_difficulty_select(self, frame) -> bool:
        """난이도 선택 화면인지 확인 - 중앙 패널의 버튼 3개 존재 여부"""
        import cv2
        import numpy as np

        # 난이도 패널 영역 (중앙)
        panel = frame[390:610, 720:1200]
        gray = cv2.cvtColor(panel, cv2.COLOR_BGR2GRAY)
        # 난이도 버튼들은 밝은 금속 질감
        # difficulty=0.123, char_select=0.079, ingame=0.004
        bright_ratio = np.sum(gray > 100) / gray.size
        return bright_ratio > 0.10

    def _select_difficulty(self, frame):
        difficulty = self._settings["bot"].get("difficulty", "hell")
        pos = DIFFICULTY_POSITIONS.get(difficulty, DIFFICULTY_POSITIONS["hell"])
        logger.info(f"Selecting difficulty: {difficulty}")

        self._controller.click(*pos)
        time.sleep(2.0)

        self._state_machine.force_state(BotState.LOADING)

    def _handle_create_game(self, frame):
        # 캐릭터 선택 화면으로 돌아온 경우
        if self._is_character_select(frame):
            self._state_machine.force_state(BotState.CHARACTER_SELECT)
        elif self._is_difficulty_select(frame):
            self._select_difficulty(frame)
        else:
            self._state_machine.force_state(BotState.LOADING)

    def _handle_loading(self, frame):
        # 로딩 완료 = 인게임 진입 (HP 구슬이 보임)
        if self._is_in_game(frame):
            logger.info("Game loaded - entering town")
            self._controller.ensure_overlay_map(self._screen)
            self._character.pre_buff()
            self._state_machine.force_state(BotState.IN_TOWN)
        else:
            time.sleep(0.5)

    # === 인게임 핸들러 ===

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
        time.sleep(2.0)
        self._death_count = 0
        # 게임 나가면 캐릭터 선택 화면으로 돌아감
        self._state_machine.force_state(BotState.CHARACTER_SELECT)

    def _cleanup(self):
        self._screen.stop()
        self._db.close()
        logger.info(f"Bot stopped. Total runs: {self._run_count}")
