from src.characters.base_character import BaseCharacter
from src.characters.sorceress import Sorceress
from src.characters.paladin import Paladin
from src.core.game_controller import GameController


def create_character(char_class: str, build: str,
                     controller: GameController, settings: dict) -> BaseCharacter:
    classes = {
        "sorceress": Sorceress,
        "paladin": Paladin,
    }

    cls = classes.get(char_class.lower())
    if cls is None:
        raise ValueError(f"Unsupported character class: {char_class}")

    return cls(build, controller, settings)
