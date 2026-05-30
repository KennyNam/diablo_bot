from src.routes.base_route import BaseRoute
from src.routes.andariel import AndarielRoute
from src.routes.mephisto import MephistoRoute
from src.routes.countess import CountessRoute
from src.core.game_controller import GameController
from src.vision.template_matcher import TemplateMatcher
from src.characters.base_character import BaseCharacter


def create_route(route_name: str, controller: GameController,
                 matcher: TemplateMatcher, character: BaseCharacter,
                 settings: dict) -> BaseRoute:
    routes = {
        "andariel": AndarielRoute,
        "mephisto": MephistoRoute,
        "countess": CountessRoute,
    }

    cls = routes.get(route_name.lower())
    if cls is None:
        raise ValueError(f"Unsupported route: {route_name}")

    return cls(controller, matcher, character, settings)
