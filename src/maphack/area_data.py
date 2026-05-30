"""D2R Area ID → 이름 매핑 및 게임 상수."""

DIFFICULTY_NAMES = {0: "Normal", 1: "Nightmare", 2: "Hell"}

AREA_NAMES = {
    0: "None",
    # Act 1
    1: "Rogue Encampment",
    2: "Blood Moor",
    3: "Cold Plains",
    4: "Stony Field",
    5: "Dark Wood",
    6: "Black Marsh",
    7: "Tamoe Highland",
    8: "Den of Evil",
    9: "Cave Level 1",
    10: "Underground Passage Level 1",
    11: "Hole Level 1",
    12: "Pit Level 1",
    13: "Cave Level 2",
    14: "Underground Passage Level 2",
    15: "Hole Level 2",
    16: "Pit Level 2",
    17: "Burial Grounds",
    18: "Crypt",
    19: "Mausoleum",
    20: "Forgotten Tower",
    21: "Tower Cellar Level 1",
    22: "Tower Cellar Level 2",
    23: "Tower Cellar Level 3",
    24: "Tower Cellar Level 4",
    25: "Tower Cellar Level 5",
    26: "Monastery Gate",
    27: "Outer Cloister",
    28: "Barracks",
    29: "Jail Level 1",
    30: "Jail Level 2",
    31: "Jail Level 3",
    32: "Inner Cloister",
    33: "Cathedral",
    34: "Catacombs Level 1",
    35: "Catacombs Level 2",
    36: "Catacombs Level 3",
    37: "Catacombs Level 4",
    38: "Tristram",
    39: "Moo Moo Farm",
    # Act 2
    40: "Lut Gholein",
    41: "Rocky Waste",
    42: "Dry Hills",
    43: "Far Oasis",
    44: "Lost City",
    45: "Valley of Snakes",
    46: "Canyon of the Magi",
    47: "Sewers Level 1",
    48: "Sewers Level 2",
    49: "Sewers Level 3",
    50: "Harem Level 1",
    51: "Harem Level 2",
    52: "Palace Cellar Level 1",
    53: "Palace Cellar Level 2",
    54: "Palace Cellar Level 3",
    55: "Stony Tomb Level 1",
    56: "Halls of the Dead Level 1",
    57: "Halls of the Dead Level 2",
    58: "Claw Viper Temple Level 1",
    59: "Stony Tomb Level 2",
    60: "Halls of the Dead Level 3",
    61: "Claw Viper Temple Level 2",
    62: "Maggot Lair Level 1",
    63: "Maggot Lair Level 2",
    64: "Maggot Lair Level 3",
    65: "Ancient Tunnels",
    66: "Tal Rasha's Tomb 1",
    67: "Tal Rasha's Tomb 2",
    68: "Tal Rasha's Tomb 3",
    69: "Tal Rasha's Tomb 4",
    70: "Tal Rasha's Tomb 5",
    71: "Tal Rasha's Tomb 6",
    72: "Tal Rasha's Tomb 7",
    73: "Duriel's Lair",
    74: "Arcane Sanctuary",
    # Act 3
    75: "Kurast Docks",
    76: "Spider Forest",
    77: "Great Marsh",
    78: "Flayer Jungle",
    79: "Lower Kurast",
    80: "Kurast Bazaar",
    81: "Upper Kurast",
    82: "Kurast Causeway",
    83: "Travincal",
    84: "Spider Cavern",
    85: "Arachnid Lair",
    86: "Swampy Pit Level 1",
    87: "Swampy Pit Level 2",
    88: "Flayer Dungeon Level 1",
    89: "Flayer Dungeon Level 2",
    90: "Swampy Pit Level 3",
    91: "Flayer Dungeon Level 3",
    92: "Sewer Level 1 (Act 3)",
    93: "Sewer Level 2 (Act 3)",
    94: "Ruined Temple",
    95: "Disused Fane",
    96: "Forgotten Reliquary",
    97: "Forgotten Temple",
    98: "Ruined Fane",
    99: "Disused Reliquary",
    100: "Durance of Hate Level 1",
    101: "Durance of Hate Level 2",
    102: "Durance of Hate Level 3",
    # Act 4
    103: "Pandemonium Fortress",
    104: "Outer Steppes",
    105: "Plains of Despair",
    106: "City of the Damned",
    107: "River of Flame",
    108: "Chaos Sanctuary",
    # Act 5
    109: "Harrogath",
    110: "Bloody Foothills",
    111: "Frigid Highlands",
    112: "Arreat Plateau",
    113: "Crystalline Passage",
    114: "Frozen River",
    115: "Glacial Trail",
    116: "Drifter Cavern",
    117: "Frozen Tundra",
    118: "Ancient's Way",
    119: "Icy Cellar",
    120: "Arreat Summit",
    121: "Nihlathak's Temple",
    122: "Halls of Anguish",
    123: "Halls of Pain",
    124: "Halls of Vaught",
    125: "Abaddon",
    126: "Pit of Acheron",
    127: "Infernal Pit",
    128: "Worldstone Keep Level 1",
    129: "Worldstone Keep Level 2",
    130: "Worldstone Keep Level 3",
    131: "Throne of Destruction",
    132: "Worldstone Chamber",
    # Uber areas
    133: "Matron's Den",
    134: "Forgotten Sands",
    135: "Furnace of Pain",
    136: "Uber Tristram",
}

# 마을 Area ID
TOWN_AREAS = {1, 40, 75, 103, 109}

# 워프포인트가 있는 지역
WAYPOINT_AREAS = {
    1, 3, 4, 5, 6, 7, 29, 32, 35,  # Act 1
    40, 41, 42, 43, 44, 46, 52, 56, 60, 74,  # Act 2
    75, 76, 77, 78, 79, 80, 81, 83, 101,  # Act 3
    103, 105, 106, 107,  # Act 4
    109, 110, 111, 112, 113, 115, 117, 118, 120, 123, 128, 129, 130,  # Act 5
}

# 보스 Area ID
BOSS_AREAS = {
    37: "Andariel",
    73: "Duriel",
    102: "Mephisto",
    108: "Diablo",
    132: "Baal",
}

# ── 오브젝트 txtFileNo 분류 (검증된 ID만) ────────────

# 워프포인트 (Act별 다양한 ID)
WAYPOINT_IDS = {
    119,        # Act 1 일반
    145,        # Act 2 일반
    156, 157,   # Act 1 Catacombs 등
    237,        # Act 4
    324,        # Act 3 Durance 등
    398, 402,   # Act 5
    429, 494, 496, 511, 539,  # Expansion
}

# 포탈/퀘스트 포탈 생성 오브젝트
PORTAL_IDS = {
    59, 60,    # Town Portal, Red Portal
    357,       # 호라존의 일지 (Arcane → Canyon of the Magi)
    449,       # Pandemonium Portal
    152,       # 오리피스 (Tal Rasha's Tomb → Duriel)
    376,       # 메피스토 다리 (Compelling Orb)
    582,       # 텔레포터 패드 (Arcane Sanctuary)
}

# 슈라인/우물
SHRINE_IDS = {2, 81, 82, 83, 84, 85, 86, 109, 110, 150, 151, 176, 177, 178, 247, 248, 382, 383, 384, 130, 131}

# 상자 (super chest 포함)
CHEST_IDS = {3, 4, 5, 6, 50, 51, 79, 80, 87, 104, 105, 106, 139, 140, 141, 174, 175, 240, 241, 354, 355, 397, 501, 502, 503, 504, 505, 506, 580, 581}

# 퀘스트/특수 오브젝트 → 라벨
QUEST_LABELS = {
    17:  "Tristram",       # 케언 스톤
    152: "Orifice",        # 오리피스 (Duriel 입구)
    269: "Summoner",       # Summoner 플랫폼 장식 (일지 근처)
    357: "Journal",        # 호라존의 일지
    376: "Bridge",         # Compelling Orb
    580: "Journal",        # Summoner 플랫폼 포탈 (일지 위치 표시)
}

QUEST_IDS = set(QUEST_LABELS.keys())

# 계단/출구는 PresetUnit type=5 로 자동 감지
EXIT_IDS: set[int] = set()

NPC_OBJECT_IDS = {
    267,   # Stash
    361,   # Larzuk's anvil
    397,   # Armor stand
}


def classify_object(txt_file_no: int) -> str:
    """오브젝트 txtFileNo → 카테고리 문자열."""
    if txt_file_no in QUEST_IDS:
        return "quest"
    if txt_file_no in WAYPOINT_IDS:
        return "waypoint"
    if txt_file_no in PORTAL_IDS:
        return "portal"
    if txt_file_no in EXIT_IDS:
        return "exit"
    if txt_file_no in SHRINE_IDS:
        return "shrine"
    if txt_file_no in CHEST_IDS:
        return "chest"
    return "other"
