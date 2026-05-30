import time

import cv2
import numpy as np
from loguru import logger

from src.characters.base_character import BaseCharacter
from src.core.game_controller import GameController


class Paladin(BaseCharacter):
    """
    해머딘 사냥 패턴:
    1. F5 홀리실드로 버프
    2. F2 텔레포트로 이동 (엔그마)
    3. F3 컨센트레이션 오라 활성화
    4. F1 블레시드 해머 연사 (좌클릭)
    """

    def __init__(self, build: str, controller: GameController, settings: dict):
        super().__init__(build, controller, settings)
        self._has_teleport = True

    def _setup_skills(self):
        bindings = self._settings["character"]["skill_bindings"]

        if self.build == "hammerdin":
            self._skill_handler.register_skill(
                "blessed_hammer", bindings.get("skill_1", "f1"), is_left_click=True,
            )
            self._skill_handler.register_skill("teleport", bindings.get("skill_2", "f2"))
            self._skill_handler.register_skill("concentration", bindings.get("skill_3", "f3"))
            self._skill_handler.register_skill("town_portal", bindings.get("skill_4", "f4"))
            self._skill_handler.register_skill("holy_shield", bindings.get("skill_5", "f5"))

    def pre_buff(self):
        logger.info("Paladin pre-buff: Holy Shield + Concentration")
        # F5 홀리실드
        self._skill_handler.cast_on_self("holy_shield")
        time.sleep(0.5)
        # F3 컨센트레이션 오라
        self._skill_handler.use_skill("concentration")
        time.sleep(0.3)
        # F1 해머를 좌클릭으로 세팅해두기
        self._skill_handler.use_skill("blessed_hammer")
        time.sleep(0.1)

    def execute_combat(self, frame: np.ndarray) -> str:
        if self._is_boss_dead(frame):
            return "boss_dead"

        boss_pos = self._find_boss_position(frame)
        target_x, target_y = boss_pos or (960, 540)

        # 1. 컨센 오라 확인 (F3)
        self._skill_handler.use_skill("concentration")
        time.sleep(0.05)

        # 2. 해머 세팅 (F1) → 좌클릭으로 연사
        self._skill_handler.use_skill("blessed_hammer")
        time.sleep(0.05)

        # 3. 보스 근처에서 해머 시전 (좌클릭)
        # 해머는 캐릭터 기준 시계 방향 회전이므로 보스 좌측 상단에서 시전
        hammer_x = target_x - 50
        hammer_y = target_y - 30
        self._controller.click(hammer_x, hammer_y)
        time.sleep(0.15)
        self._controller.click(hammer_x, hammer_y)
        time.sleep(0.15)
        self._controller.click(hammer_x, hammer_y)
        time.sleep(0.15)

        return "fighting"

    def teleport(self, x: int, y: int):
        """F2 텔레포트로 이동"""
        self._skill_handler.use_skill("teleport", x, y)

    def _find_boss_position(self, frame: np.ndarray) -> tuple[int, int] | None:
        hp_bar_region = frame[20:50, 600:1320]
        hsv = cv2.cvtColor(hp_bar_region, cv2.COLOR_BGR2HSV)

        lower = np.array([0, 100, 100])
        upper = np.array([10, 255, 255])
        mask = cv2.inRange(hsv, lower, upper)

        if cv2.countNonZero(mask) > 100:
            return (960, 540)
        return None

    def _is_boss_dead(self, frame: np.ndarray) -> bool:
        hp_bar_region = frame[20:50, 600:1320]
        hsv = cv2.cvtColor(hp_bar_region, cv2.COLOR_BGR2HSV)

        lower = np.array([0, 100, 100])
        upper = np.array([10, 255, 255])
        mask = cv2.inRange(hsv, lower, upper)

        return cv2.countNonZero(mask) < 50
