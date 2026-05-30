from loguru import logger

from src.items.item_detector import DetectedItem


# Rune tier mapping
RUNE_TIERS = {
    "El": 1, "Eld": 2, "Tir": 3, "Nef": 4, "Eth": 5,
    "Ith": 6, "Tal": 7, "Ral": 8, "Ort": 9, "Thul": 10,
    "Amn": 11, "Sol": 12, "Shael": 13, "Dol": 14, "Hel": 15,
    "Io": 16, "Lum": 17, "Ko": 18, "Fal": 19, "Lem": 20,
    "Pul": 21, "Um": 22, "Mal": 23, "Ist": 24, "Gul": 25,
    "Vex": 26, "Ohm": 27, "Lo": 28, "Sur": 29, "Ber": 30,
    "Jah": 31, "Cham": 32, "Zod": 33,
}

# High-value unique items to always pick up
HIGH_VALUE_UNIQUES = {
    "Harlequin Crest", "Shako",
    "Griffon's Eye",
    "Skin of the Vipermagi",
    "The Oculus",
    "Death's Fathom",
    "War Traveler",
    "Stone of Jordan",
    "Bul-Kathos' Wedding Band",
    "Mara's Kaleidoscope",
    "Chance Guards",
    "Arachnid Mesh",
    "Tal Rasha's",  # partial match for set pieces
    "Herald of Zakarum",
    "Enigma",
    "Infinity",
    "Chains of Honor",
}

# Keys for Uber Tristram
KEYS = {"Key of Terror", "Key of Hate", "Key of Destruction"}


class ItemFilter:
    def __init__(self, settings: dict):
        self._settings = settings["items"]
        self._min_rune_tier = self._settings.get("min_rune_tier", 22)

    def filter(self, items: list[DetectedItem]) -> list[DetectedItem]:
        filtered = []
        for item in items:
            if self._should_pickup(item):
                filtered.append(item)
        return filtered

    def _should_pickup(self, item: DetectedItem) -> bool:
        quality = item.quality
        name = item.name

        # Always pick up high-value uniques
        if any(hv.lower() in name.lower() for hv in HIGH_VALUE_UNIQUES):
            logger.info(f"HIGH VALUE: {name}")
            return True

        # Always pick up keys
        if any(key.lower() in name.lower() for key in KEYS):
            return True

        # Quality-based filtering
        if quality == "unique" and self._settings.get("pickup_unique", True):
            return True
        if quality == "set" and self._settings.get("pickup_set", True):
            return True
        if quality == "rare" and self._settings.get("pickup_rare", False):
            return True
        if quality == "magic" and self._settings.get("pickup_magic", False):
            return True

        # Rune filtering
        if quality == "rune":
            return self._check_rune(name)

        # Charm detection
        if self._settings.get("pickup_charms", True):
            if "charm" in name.lower() or "grand charm" in name.lower():
                return True

        # Essence detection
        if self._settings.get("pickup_essences", True):
            if "essence" in name.lower():
                return True

        return False

    def _check_rune(self, name: str) -> bool:
        for rune_name, tier in RUNE_TIERS.items():
            if rune_name.lower() in name.lower():
                if tier >= self._min_rune_tier:
                    if tier >= 28:
                        logger.info(f"HIGH RUNE: {rune_name} (tier {tier})")
                    return True
                return False
        return False

    def is_high_value(self, item: DetectedItem) -> bool:
        if any(hv.lower() in item.name.lower() for hv in HIGH_VALUE_UNIQUES):
            return True
        if item.quality == "rune":
            for rune_name, tier in RUNE_TIERS.items():
                if rune_name.lower() in item.name.lower() and tier >= 28:
                    return True
        return False
