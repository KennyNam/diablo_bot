from enum import Enum, auto
from typing import Callable

from loguru import logger


class BotState(Enum):
    INITIALIZING = auto()
    IN_MENU = auto()
    CHARACTER_SELECT = auto()
    CREATING_GAME = auto()
    LOADING = auto()
    IN_TOWN = auto()
    NAVIGATING = auto()
    FIGHTING = auto()
    LOOTING = auto()
    RETURNING_TO_TOWN = auto()
    REPAIRING = auto()
    STASHING = auto()
    EXITING_GAME = auto()
    DEAD = auto()
    ERROR = auto()
    STOPPED = auto()


class StateMachine:
    def __init__(self):
        self._state = BotState.INITIALIZING
        self._transitions: dict[BotState, list[BotState]] = {
            BotState.INITIALIZING: [BotState.IN_MENU, BotState.CHARACTER_SELECT, BotState.ERROR],
            BotState.IN_MENU: [BotState.CHARACTER_SELECT, BotState.STOPPED, BotState.ERROR],
            BotState.CHARACTER_SELECT: [BotState.CREATING_GAME, BotState.LOADING, BotState.ERROR, BotState.STOPPED],
            BotState.CREATING_GAME: [BotState.LOADING, BotState.CHARACTER_SELECT, BotState.ERROR],
            BotState.LOADING: [BotState.IN_TOWN, BotState.CHARACTER_SELECT, BotState.ERROR],
            BotState.IN_TOWN: [
                BotState.NAVIGATING, BotState.REPAIRING, BotState.STASHING,
                BotState.EXITING_GAME, BotState.ERROR, BotState.STOPPED,
            ],
            BotState.NAVIGATING: [
                BotState.FIGHTING, BotState.IN_TOWN,
                BotState.RETURNING_TO_TOWN, BotState.DEAD, BotState.ERROR,
            ],
            BotState.FIGHTING: [
                BotState.LOOTING, BotState.NAVIGATING,
                BotState.RETURNING_TO_TOWN, BotState.DEAD, BotState.ERROR,
            ],
            BotState.LOOTING: [
                BotState.NAVIGATING, BotState.RETURNING_TO_TOWN,
                BotState.FIGHTING, BotState.ERROR,
            ],
            BotState.RETURNING_TO_TOWN: [BotState.IN_TOWN, BotState.ERROR],
            BotState.REPAIRING: [BotState.IN_TOWN, BotState.ERROR],
            BotState.STASHING: [BotState.IN_TOWN, BotState.ERROR],
            BotState.EXITING_GAME: [BotState.IN_MENU, BotState.CHARACTER_SELECT, BotState.CREATING_GAME, BotState.ERROR],
            BotState.DEAD: [BotState.IN_TOWN, BotState.EXITING_GAME, BotState.STOPPED, BotState.ERROR],
            BotState.ERROR: [BotState.INITIALIZING, BotState.STOPPED],
        }
        self._callbacks: dict[BotState, list[Callable]] = {}

    @property
    def state(self) -> BotState:
        return self._state

    def transition(self, new_state: BotState) -> bool:
        allowed = self._transitions.get(self._state, [])
        if new_state not in allowed:
            logger.warning(f"Invalid transition: {self._state.name} -> {new_state.name}")
            return False

        old_state = self._state
        self._state = new_state
        logger.info(f"State: {old_state.name} -> {new_state.name}")

        for callback in self._callbacks.get(new_state, []):
            callback(old_state, new_state)

        return True

    def on_enter(self, state: BotState, callback: Callable):
        self._callbacks.setdefault(state, []).append(callback)

    def force_state(self, state: BotState):
        logger.warning(f"Force state: {self._state.name} -> {state.name}")
        self._state = state
