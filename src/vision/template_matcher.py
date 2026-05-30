from pathlib import Path

import cv2
import numpy as np
from loguru import logger

TEMPLATE_DIR = Path(__file__).parent.parent / "data" / "templates"


class MatchResult:
    def __init__(self, name: str, x: int, y: int, w: int, h: int, confidence: float):
        self.name = name
        self.x = x
        self.y = y
        self.w = w
        self.h = h
        self.confidence = confidence

    @property
    def center(self) -> tuple[int, int]:
        return (self.x + self.w // 2, self.y + self.h // 2)


class TemplateMatcher:
    def __init__(self, threshold: float = 0.8):
        self._threshold = threshold
        self._templates: dict[str, np.ndarray] = {}
        self._load_templates()

    def _load_templates(self):
        if not TEMPLATE_DIR.exists():
            TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
            logger.warning(f"Template directory created (empty): {TEMPLATE_DIR}")
            return

        for file in TEMPLATE_DIR.rglob("*.png"):
            name = file.stem
            img = cv2.imread(str(file), cv2.IMREAD_COLOR)
            if img is not None:
                self._templates[name] = img
                logger.debug(f"Template loaded: {name}")

        logger.info(f"Loaded {len(self._templates)} templates")

    def match_template(self, frame: np.ndarray, template_name: str,
                       threshold: float | None = None) -> MatchResult | None:
        template = self._templates.get(template_name)
        if template is None:
            return None

        thresh = threshold or self._threshold
        result = cv2.matchTemplate(frame, template, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)

        if max_val >= thresh:
            h, w = template.shape[:2]
            return MatchResult(template_name, max_loc[0], max_loc[1], w, h, max_val)
        return None

    def match_all(self, frame: np.ndarray, template_name: str,
                  threshold: float | None = None) -> list[MatchResult]:
        template = self._templates.get(template_name)
        if template is None:
            return []

        thresh = threshold or self._threshold
        result = cv2.matchTemplate(frame, template, cv2.TM_CCOEFF_NORMED)
        locations = np.where(result >= thresh)

        matches = []
        h, w = template.shape[:2]
        for pt in zip(*locations[::-1]):
            matches.append(MatchResult(template_name, pt[0], pt[1], w, h, result[pt[1], pt[0]]))

        return self._nms(matches)

    def _nms(self, matches: list[MatchResult], overlap_thresh: float = 0.5) -> list[MatchResult]:
        if not matches:
            return []

        matches.sort(key=lambda m: m.confidence, reverse=True)
        kept = []
        for m in matches:
            overlap = False
            for k in kept:
                if self._iou(m, k) > overlap_thresh:
                    overlap = True
                    break
            if not overlap:
                kept.append(m)
        return kept

    @staticmethod
    def _iou(a: MatchResult, b: MatchResult) -> float:
        x1 = max(a.x, b.x)
        y1 = max(a.y, b.y)
        x2 = min(a.x + a.w, b.x + b.w)
        y2 = min(a.y + a.h, b.y + b.h)

        inter = max(0, x2 - x1) * max(0, y2 - y1)
        area_a = a.w * a.h
        area_b = b.w * b.h
        union = area_a + area_b - inter

        return inter / union if union > 0 else 0

    def match_any(self, frame: np.ndarray, template_names: list[str]) -> MatchResult | None:
        best = None
        for name in template_names:
            result = self.match_template(frame, name)
            if result and (best is None or result.confidence > best.confidence):
                best = result
        return best

    def detect_game_state(self, frame: np.ndarray) -> str:
        state_templates = {
            "main_menu": "menu_screen",
            "character_select": "char_select_screen",
            "loading": "loading_screen",
            "in_game": "hp_globe",
        }
        for state, template in state_templates.items():
            if self.match_template(frame, template):
                return state
        return "unknown"
