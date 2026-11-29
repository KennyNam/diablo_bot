"""
D2R 프로세스 메모리 읽기 모듈.

D2RMH (MIT License, soarqin) 의 오프셋/구조체 정보를 참고하여 Python으로 포팅.
메모리를 읽기만 하며, 쓰기/주입/후킹은 하지 않음.
"""

import ctypes
import ctypes.wintypes
import struct
from dataclasses import dataclass

import pymem
import pymem.process
from loguru import logger


# ── Windows API 상수/구조체 ────────────────────────
class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BaseAddress", ctypes.c_ulonglong),
        ("AllocationBase", ctypes.c_ulonglong),
        ("AllocationProtect", ctypes.wintypes.DWORD),
        ("RegionSize", ctypes.c_ulonglong),
        ("State", ctypes.wintypes.DWORD),
        ("Protect", ctypes.wintypes.DWORD),
        ("Type", ctypes.wintypes.DWORD),
    ]

MEM_COMMIT = 0x1000
READABLE_PROTECTIONS = {0x02, 0x04, 0x08, 0x20, 0x40, 0x80}


# ── D2R 구조체 오프셋 (d2rdefs.h 기준) ────────────────

# UnitAny (0x160 bytes)
UNIT_TYPE = 0x00            # uint32 (0=Player, 1=Monster, 2=Object, 4=Item)
UNIT_TXT_FILE_NO = 0x04     # uint32
UNIT_ID = 0x08              # uint32
UNIT_MODE = 0x0C            # uint32
UNIT_UNION_PTR = 0x10       # uint64 (PlayerData/MonsterData/ObjectData)
UNIT_ACT_PTR = 0x20         # uint64
UNIT_PATH_PTR = 0x38        # uint64
UNIT_STAT_LIST_PTR = 0x88   # uint64
UNIT_INVENTORY_PTR = 0x90   # uint64
UNIT_SKILL_PTR = 0x100      # uint64
UNIT_NEXT_PTR = 0x150       # uint64 (다음 유닛 linked list)
UNIT_ROOM_NEXT_PTR = 0x158  # uint64

# DynamicPath (player/monster)
PATH_OFFSET_X = 0x00        # uint16
PATH_POS_X = 0x02           # uint16
PATH_OFFSET_Y = 0x04        # uint16
PATH_POS_Y = 0x06           # uint16
PATH_MAP_POS_X = 0x08       # uint32
PATH_MAP_POS_Y = 0x0C       # uint32
PATH_TARGET_X = 0x10        # uint32
PATH_TARGET_Y = 0x14        # uint32
PATH_ROOM1_PTR = 0x20       # uint64

# StaticPath (object)
STATIC_ROOM1_PTR = 0x00     # uint64
STATIC_MAP_POS_X = 0x08     # uint32
STATIC_MAP_POS_Y = 0x0C     # uint32
STATIC_POS_X = 0x10         # uint32
STATIC_POS_Y = 0x14         # uint32

# DrlgAct (현재 D2R 버전: 전체 -8 시프트)
ACT_ROOM1_PTR = 0x18        # uint64
ACT_ID = 0x20               # uint32
ACT_SEED_PTR = 0x48         # uint64 (맵 시드 구조체 포인터)
ACT_MISC_PTR = 0x70         # uint64

# DrlgMisc
MISC_REAL_TOMB = 0x120      # uint32
MISC_DIFFICULTY = 0x830     # uint8
MISC_SUPER_TOMB = 0x874     # uint32

# DrlgRoom1
ROOM1_ROOMS_NEAR_PTR = 0x00 # uint64
ROOM1_ROOM2_PTR = 0x18      # uint64
ROOM1_ROOMS_NEAR = 0x40     # uint32
ROOM1_ACT_PTR = 0x48        # uint64
ROOM1_UNIT_FIRST = 0xA8     # uint64
ROOM1_NEXT_PTR = 0xB0       # uint64

# DrlgRoom2
ROOM2_ROOMS_NEAR_COUNT = 0x08  # uint32 (인접 Room2 개수)
ROOM2_ROOMS_NEAR_PTR = 0x10   # uint64 (인접 Room2* 배열 포인터)
ROOM2_NEXT_PTR = 0x48         # uint64
ROOM2_ROOM1_PTR = 0x58      # uint64
ROOM2_POS_X = 0x60          # uint32
ROOM2_POS_Y = 0x64          # uint32
ROOM2_SIZE_X = 0x68         # uint32
ROOM2_SIZE_Y = 0x6C         # uint32
ROOM2_PRESET_TYPE = 0x74    # uint32
ROOM2_LEVEL_PTR = 0x90      # uint64

# DrlgLevel
LEVEL_ID = 0x1F8            # uint32

# MonsterData
MONSTER_FLAG = 0x1A          # uint8  (0x02=Champion, 0x04=Unique, 0x08=SuperUnique)
MONSTER_ENCHANTS = 0x20      # uint8[9]
MONSTER_UNIQUE_NO = 0x2A     # uint16

# StatList 구조체 (base + full 두 세트)
STAT_LIST_BASE_STAT = 0x30    # uint64 → base Stat 배열
STAT_LIST_BASE_COUNT = 0x38   # uint16
STAT_LIST_FULL_STAT = 0x88    # uint64 → full Stat 배열
STAT_LIST_FULL_COUNT = 0x90   # uint16
STAT_LIST_NEXT = 0x08         # uint64 → 다음 StatList (링크드 리스트)
# 각 Stat 엔트리 (8 bytes)
STAT_ENTRY_SIZE = 8
STAT_LAYER = 0x00            # uint16
STAT_ID = 0x02               # uint16
STAT_VALUE = 0x04            # int32

# 주요 Stat ID
STAT_LEVEL = 12
STAT_FIRE_RES = 39
STAT_LIGHTNING_RES = 41
STAT_COLD_RES = 43
STAT_POISON_RES = 45
STAT_PHYS_RES = 36
STAT_MAGIC_RES = 37
STAT_ITEM_NUMSOCKETS = 194

# Map seed (obfuscated)
SEED_CHECK_OFFSET = 0x110
SEED_OFFSET_A = 0x840
SEED_OFFSET_B = 0x10C0

# UnitHashTable
HASH_TABLE_SIZE = 0x80       # 128 buckets
HASH_PLAYER_OFFSET = 0x00
HASH_MONSTER_OFFSET = 0x80 * 8    # 0x400
HASH_OBJECT_OFFSET = 0x100 * 8    # 0x800
HASH_ITEM_OFFSET = 0x200 * 8      # 0x1000

# UI panel offsets from uiBaseAddr
UI_INVENTORY = 0x01
UI_CHARACTER = 0x02
UI_SKILL_SELECT = 0x03
UI_SKILL_TREE = 0x04
UI_CHAT = 0x08
UI_SYSTEM_MENU = 0x09
UI_INGAME_MAP = 0x0A
UI_QUEST = 0x0E
UI_WAYPOINT = 0x13
UI_PARTY = 0x15
UI_MERCENARY = 0x1E

from src.maphack.area_data import (
    classify_object, WAYPOINT_IDS, PORTAL_IDS, EXIT_IDS, SHRINE_IDS, CHEST_IDS,
    BOSS_MONSTER_IDS, BOSS_AREAS, NOTABLE_BASE_ITEMS,
)

# Pattern signatures (현재 D2R 버전 대응: 바이트3 와일드카드)
PATTERNS = {
    "hashTable": (
        bytes([0x48, 0x03, 0xC7, 0x49, 0x8B, 0x8C, 0xC6]),
        bytes([0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF]),
    ),
    "ui": (
        # 48 89 45 ?? 4C 8D 35 (B7→가변, 와일드카드 처리)
        bytes([0x48, 0x89, 0x45, 0x00, 0x4C, 0x8D, 0x35]),
        bytes([0xFF, 0xFF, 0xFF, 0x00, 0xFF, 0xFF, 0xFF]),
    ),
    "expansion": (
        # 48 8B 05 ?? ?? ?? ?? 48 8B D9 (뒤 부분 축소)
        bytes([0x48, 0x8B, 0x05, 0x00, 0x00, 0x00, 0x00, 0x48, 0x8B, 0xD9]),
        bytes([0xFF, 0xFF, 0xFF, 0x00, 0x00, 0x00, 0x00, 0xFF, 0xFF, 0xFF]),
    ),
}


@dataclass
class PlayerInfo:
    name: str = ""
    x: int = 0
    y: int = 0
    act: int = 0
    area_id: int = 0
    difficulty: int = 0  # 0=normal, 1=nightmare, 2=hell
    map_seed: int = 0
    real_tomb_area: int = 0  # 듀리엘이 있는 진짜 무덤 Area ID


@dataclass
class MapMonsterInfo:
    x: int = 0
    y: int = 0
    txt_file_no: int = 0
    mode: int = 0
    is_unique: bool = False
    is_champion: bool = False
    is_super_unique: bool = False
    is_boss: bool = False        # 퀘스트 보스 (Andariel, Duriel 등)
    level: int = 0
    immunities: list[str] = None  # ["fire","cold","light","poison","phys","magic"]
    enchants: list[int] = None

    def __post_init__(self):
        if self.enchants is None:
            self.enchants = []
        if self.immunities is None:
            self.immunities = []

    @property
    def monster_rank(self) -> str:
        """몬스터 등급 문자열."""
        if self.is_boss:
            return "Boss"
        if self.is_super_unique:
            return "SUnique"
        if self.is_unique:
            return "Unique"
        if self.is_champion:
            return "Champion"
        return "Normal"


@dataclass
class MapObjectInfo:
    x: int = 0
    y: int = 0
    txt_file_no: int = 0
    mode: int = 0

    @property
    def category(self) -> str:
        return classify_object(self.txt_file_no)

    @property
    def is_waypoint(self) -> bool:
        return self.txt_file_no in WAYPOINT_IDS

    @property
    def is_portal(self) -> bool:
        return self.txt_file_no in PORTAL_IDS

    @property
    def is_exit(self) -> bool:
        return self.txt_file_no in EXIT_IDS

    @property
    def is_shrine(self) -> bool:
        return self.txt_file_no in SHRINE_IDS

    @property
    def is_chest(self) -> bool:
        return self.txt_file_no in CHEST_IDS


# 아이템 txtFileNo (D2R 기준: 클래식 대비 +10)
ITEM_SMALL_CHARM = 613
ITEM_LARGE_CHARM = 614
ITEM_GRAND_CHARM = 615
ITEM_RUNE_BASE = 620       # 620~652 = 룬 (El~Zod, D2R 기준)

CHARM_IDS = {ITEM_SMALL_CHARM, ITEM_LARGE_CHARM, ITEM_GRAND_CHARM}
CHARM_NAMES = {
    ITEM_SMALL_CHARM: "Small Charm",
    ITEM_LARGE_CHARM: "Large Charm",
    ITEM_GRAND_CHARM: "Grand Charm",
}

RUNE_NAMES = {
    620: "El", 621: "Eld", 622: "Tir", 623: "Nef", 624: "Eth",
    625: "Ith", 626: "Tal", 627: "Ral", 628: "Ort", 629: "Thul",
    630: "Amn", 631: "Sol", 632: "Shael", 633: "Dol", 634: "Hel",
    635: "Io", 636: "Lum", 637: "Ko", 638: "Fal", 639: "Lem",
    640: "Pul", 641: "Um", 642: "Mal", 643: "Ist", 644: "Gul",
    645: "Vex", 646: "Ohm", 647: "Lo", 648: "Sur", 649: "Ber",
    650: "Jah", 651: "Cham", 652: "Zod",
}


@dataclass
class MapItemInfo:
    """바닥에 떨어진 아이템."""
    x: int = 0
    y: int = 0
    txt_file_no: int = 0
    quality: int = 0   # 1=inferior,2=normal,3=superior,4=magic,5=set,6=rare,7=unique
    sockets: int = 0

    @property
    def is_charm(self) -> bool:
        return self.txt_file_no in CHARM_IDS

    @property
    def is_rune(self) -> bool:
        return ITEM_RUNE_BASE <= self.txt_file_no <= 652

    @property
    def is_notable_base(self) -> bool:
        return self.txt_file_no in NOTABLE_BASE_ITEMS

    @property
    def display_name(self) -> str:
        if self.is_charm:
            return CHARM_NAMES.get(self.txt_file_no, "Charm")
        if self.is_rune:
            name = RUNE_NAMES.get(self.txt_file_no, "Rune")
            num = self.txt_file_no - ITEM_RUNE_BASE + 1
            return f"{name}(#{num})"
        base_name = NOTABLE_BASE_ITEMS.get(self.txt_file_no, "")
        if base_name and self.sockets > 0:
            return f"{base_name} {self.sockets}S"
        if base_name:
            return base_name
        if self.sockets > 0:
            return f"{self.sockets}S"
        return ""


@dataclass
class PresetUnitInfo:
    """Room2에서 읽은 고정 오브젝트 (방문 안 한 방 포함)."""
    x: int = 0       # 월드 서브타일 좌표
    y: int = 0
    txt_file_no: int = 0
    unit_type: int = 0   # 1=monster, 2=object, 5=tile/warp
    area_id: int = 0
    dest_area_id: int = 0  # type=5 타일 출구의 목적지 Area ID

# PresetUnit 오프셋 (0x30 bytes per node)
PRESET_TXT = 0x04       # uint32
PRESET_POS_X = 0x08     # uint32 (방 내 상대좌표)
PRESET_NEXT = 0x10      # uint64
PRESET_TYPE = 0x20      # uint32
PRESET_POS_Y = 0x24     # uint32

# type=5 → 타일/출구 워프
PRESET_TYPE_TILE = 5


@dataclass
class RoomInfo:
    x: int = 0       # 타일 좌표
    y: int = 0
    w: int = 0       # 타일 크기
    h: int = 0
    area_id: int = 0

    @property
    def world_x(self) -> int:
        """서브타일 좌표 (게임 좌표)."""
        return self.x * 5

    @property
    def world_y(self) -> int:
        return self.y * 5

    @property
    def world_w(self) -> int:
        return self.w * 5

    @property
    def world_h(self) -> int:
        return self.h * 5


# 용병 txtFileNo (몬스터 목록에서 제외)
MERCENARY_TXT_IDS = {
    271, 338, 359, 560, 561,  # Act1~5 용병
    # 소환수
    363, 364, 365, 366,       # 네크 골렘/스켈
}


@dataclass
class UIState:
    inventory: bool = False
    character: bool = False
    skill_tree: bool = False
    chat: bool = False
    system_menu: bool = False
    ingame_map: bool = False
    quest: bool = False
    waypoint: bool = False
    party: bool = False


class D2RMemoryReader:
    def __init__(self):
        self._pm: pymem.Pymem | None = None
        self._base_addr: int = 0
        self._base_size: int = 0

        # Resolved addresses
        self._hash_table_addr: int = 0
        self._ui_addr: int = 0
        self._expansion_addr: int = 0
        self._map_seed_addr: int = 0
        self._roster_data_addr: int = 0
        self._game_info_addr: int = 0

        self._player = PlayerInfo()
        self._monsters: list[MapMonsterInfo] = []
        self._objects: list[MapObjectInfo] = []
        self._items: list[MapItemInfo] = []
        self._rooms: list[RoomInfo] = []
        self._preset_units: list[PresetUnitInfo] = []
        self._ui_state = UIState()
        self._player_act_ptr: int = 0

        # 진단 정보
        self._scan_errors: int = 0
        self._patterns_found: dict[str, bool] = {}

    @property
    def player(self) -> PlayerInfo:
        return self._player

    @property
    def monsters(self) -> list[MapMonsterInfo]:
        return self._monsters

    @property
    def objects(self) -> list[MapObjectInfo]:
        return self._objects

    @property
    def rooms(self) -> list[RoomInfo]:
        return self._rooms

    @property
    def items(self) -> list[MapItemInfo]:
        return self._items

    @property
    def preset_units(self) -> list[PresetUnitInfo]:
        return self._preset_units

    @property
    def ui_state(self) -> UIState:
        return self._ui_state

    @property
    def connected(self) -> bool:
        return self._pm is not None and self._hash_table_addr != 0

    @property
    def scan_diagnostics(self) -> dict:
        return {
            "base_addr": f"0x{self._base_addr:X}" if self._base_addr else None,
            "base_size": f"0x{self._base_size:X}" if self._base_size else None,
            "scan_errors": self._scan_errors,
            "patterns": self._patterns_found,
            "addresses": {
                "hashTable": f"0x{self._hash_table_addr:X}" if self._hash_table_addr else None,
                "ui": f"0x{self._ui_addr:X}" if self._ui_addr else None,
                "expansion": f"0x{self._expansion_addr:X}" if self._expansion_addr else None,
                "mapSeed": f"0x{self._map_seed_addr:X}" if self._map_seed_addr else None,
                "rosterData": f"0x{self._roster_data_addr:X}" if self._roster_data_addr else None,
                "gameInfo": f"0x{self._game_info_addr:X}" if self._game_info_addr else None,
            },
        }

    def is_admin(self) -> bool:
        try:
            return ctypes.windll.shell32.IsUserAnAdmin() != 0
        except Exception:
            return False

    def connect(self) -> bool:
        if not self.is_admin():
            logger.warning("관리자 권한 없이 실행됨 — 메모리 읽기가 실패할 수 있음")

        try:
            self._pm = pymem.Pymem("D2R.exe")
            module = pymem.process.module_from_name(
                self._pm.process_handle, "D2R.exe"
            )
            self._base_addr = module.lpBaseOfDll
            self._base_size = module.SizeOfImage
            logger.info(f"D2R.exe attached: base=0x{self._base_addr:X}, size=0x{self._base_size:X}")

            self._scan_patterns()
            return self.connected
        except pymem.exception.ProcessNotFound:
            logger.error("D2R.exe 프로세스를 찾을 수 없음")
            return False
        except pymem.exception.CouldNotOpenProcess:
            logger.error("D2R.exe에 접근할 수 없음 (관리자 권한 필요)")
            return False
        except Exception as e:
            logger.error(f"D2R.exe 연결 실패: {e}")
            return False

    def disconnect(self):
        if self._pm:
            try:
                self._pm.close_process()
            except Exception:
                pass
            self._pm = None

    # ── 패턴 스캔 ──────────────────────────────────

    def _read_process_memory(self) -> bytes:
        """VirtualQueryEx로 읽기 가능한 영역만 정확히 읽음."""
        mem = bytearray(self._base_size)
        self._scan_errors = 0
        kernel32 = ctypes.windll.kernel32
        mbi = MEMORY_BASIC_INFORMATION()
        addr = self._base_addr

        while addr < self._base_addr + self._base_size:
            result = kernel32.VirtualQueryEx(
                self._pm.process_handle,
                ctypes.c_ulonglong(addr),
                ctypes.byref(mbi),
                ctypes.sizeof(mbi),
            )
            if result == 0:
                break
            if mbi.State == MEM_COMMIT and mbi.Protect in READABLE_PROTECTIONS:
                rsize = min(mbi.RegionSize, self._base_addr + self._base_size - addr)
                offset = addr - self._base_addr
                try:
                    chunk = self._pm.read_bytes(addr, rsize)
                    mem[offset:offset + rsize] = chunk
                except Exception:
                    self._scan_errors += 1
            addr += mbi.RegionSize

        return bytes(mem)

    def _scan_patterns(self):
        mem = self._read_process_memory()
        logger.info(f"메모리 스캔 완료: {len(mem):,} bytes, 에러: {self._scan_errors}")

        # hashTable: baseAddr + rel (절대 오프셋)
        off = self._search_pattern(mem, *PATTERNS["hashTable"])
        self._patterns_found["hashTable"] = off != -1
        if off != -1:
            rel = struct.unpack_from("<i", mem, off + 7)[0]
            self._hash_table_addr = self._base_addr + rel
            logger.info(f"HashTable: 0x{self._hash_table_addr:X}")
        else:
            logger.error("패턴 미발견: hashTable")

        # UI: 4C 8D 35 (LEA r14) → 결과 메모리가 0/1로만 구성된 후보 선택
        self._ui_addr = self._find_ui_addr(mem)
        self._patterns_found["ui"] = self._ui_addr != 0
        if self._ui_addr:
            logger.info(f"UI: 0x{self._ui_addr:X}")
        else:
            logger.warning("패턴 미발견: ui")

        # expansion: 48 8B 05 ?? ?? ?? ?? 48 8B D9 → 값이 유효한 포인터인 후보
        self._expansion_addr = self._find_expansion_addr(mem)
        self._patterns_found["expansion"] = self._expansion_addr != 0
        if self._expansion_addr:
            logger.info(f"Expansion: 0x{self._expansion_addr:X}")
        else:
            logger.warning("패턴 미발견: expansion")

        # mapSeed: hashTable에서 읽은 플레이어 Act → DrlgMisc에서 직접 탐색
        # (패턴이 변경되어 직접 구조체 체인으로 접근)
        self._patterns_found["mapSeed"] = True  # 구조체 체인으로 대체
        logger.info("MapSeed: 구조체 체인으로 접근 (패턴 불필요)")

    def _find_ui_addr(self, mem: bytes) -> int:
        """4C 8D 35 패턴 중 결과 메모리가 UI 배열(0/1)인 주소를 찾음."""
        plen = 3
        pattern = bytes([0x4C, 0x8D, 0x35])
        for i in range(len(mem) - 10):
            if mem[i] != 0x4C or mem[i+1] != 0x8D or mem[i+2] != 0x35:
                continue
            rel = struct.unpack_from("<i", mem, i + 3)[0]
            target = self._base_addr + i + 7 + rel
            try:
                data = self._pm.read_bytes(target, 0x28)
                # UI 배열: 모든 바이트가 0 또는 1
                if all(b in (0, 1) for b in data):
                    # 추가 검증: 앞 4바이트가 48 89 45 ?? (mov [rbp+xx], rax)
                    if i >= 4 and mem[i-4] == 0x48 and mem[i-3] == 0x89 and mem[i-2] == 0x45:
                        return target
            except Exception:
                pass
        # fallback: 48 89 45 체크 없이 첫 번째 유효 후보
        for i in range(len(mem) - 10):
            if mem[i] != 0x4C or mem[i+1] != 0x8D or mem[i+2] != 0x35:
                continue
            rel = struct.unpack_from("<i", mem, i + 3)[0]
            target = self._base_addr + i + 7 + rel
            try:
                data = self._pm.read_bytes(target, 0x28)
                if all(b in (0, 1) for b in data):
                    return target
            except Exception:
                pass
        return 0

    def _find_expansion_addr(self, mem: bytes) -> int:
        """48 8B 05 ?? ?? ?? ?? 48 8B D9 패턴에서 유효한 확장팩 플래그를 찾음."""
        pat = PATTERNS["expansion"][0]
        mask = PATTERNS["expansion"][1]
        plen = len(pat)
        for i in range(len(mem) - plen):
            found = True
            for j in range(plen):
                if (mem[i+j] & mask[j]) != (pat[j] & mask[j]):
                    found = False
                    break
            if not found:
                continue
            rel = struct.unpack_from("<i", mem, i + 3)[0]
            target = self._base_addr + i + 7 + rel
            try:
                val = self._pm.read_ulonglong(target)
                # expansion 주소는 유효한 힙 포인터 (값 > 0x10000)
                if 0x10000 < val < 0x7FFFFFFFFFFF:
                    return target
            except Exception:
                pass
        return 0

    @staticmethod
    def _search_pattern(mem: bytes, pattern: bytes, mask: bytes) -> int:
        """마스크 기반 패턴 검색 (최적화: 첫 바이트 빠른 건너뛰기)"""
        plen = len(pattern)
        mlen = len(mem) - plen
        first_byte = pattern[0]
        i = 0
        while i < mlen:
            # 첫 바이트 빠른 매칭
            if mem[i] != first_byte:
                i += 1
                continue
            # 나머지 검증
            found = True
            for j in range(1, plen):
                if (mem[i + j] & mask[j]) != (pattern[j] & mask[j]):
                    found = False
                    break
            if found:
                return i
            i += 1
        return -1

    # ── 메모리 읽기 헬퍼 ──────────────────────────────

    def _read_uint8(self, addr: int) -> int | None:
        try:
            return self._pm.read_uchar(addr)
        except Exception:
            return None

    def _read_uint16(self, addr: int) -> int | None:
        try:
            return self._pm.read_ushort(addr)
        except Exception:
            return None

    def _read_uint32(self, addr: int) -> int | None:
        try:
            return self._pm.read_uint(addr)
        except Exception:
            return None

    def _read_uint64(self, addr: int) -> int | None:
        try:
            return self._pm.read_ulonglong(addr)
        except Exception:
            return None

    def _read_bytes(self, addr: int, size: int) -> bytes | None:
        try:
            return self._pm.read_bytes(addr, size)
        except Exception:
            return None

    def _read_string(self, addr: int, size: int = 16) -> str:
        data = self._read_bytes(addr, size)
        if data is None:
            return ""
        return data.split(b"\x00")[0].decode("utf-8", errors="ignore")

    # ── 게임 데이터 읽기 ──────────────────────────────

    def read_map_seed(self) -> int | None:
        """맵 시드 읽기 - 패턴 주소 또는 구조체 체인 방식."""
        # 방법 1: 패턴 기반 (mapSeed 패턴 찾은 경우)
        if self._map_seed_addr:
            seed_ptr = self._read_uint64(self._map_seed_addr)
            if seed_ptr:
                seed_check = self._read_uint32(seed_ptr + SEED_CHECK_OFFSET)
                if seed_check is not None:
                    offset = SEED_OFFSET_A if seed_check else SEED_OFFSET_B
                    seed = self._read_uint32(seed_ptr + offset)
                    if seed:
                        return seed

        # 방법 2: 구조체 체인 (Player → Act → Seed)
        return self._read_map_seed_from_act()

    def _read_map_seed_from_act(self) -> int | None:
        """Act → SeedPtr 구조체에서 맵 시드 직접 읽기."""
        if not self._player_act_ptr:
            return None
        seed_ptr = self._read_uint64(self._player_act_ptr + ACT_SEED_PTR)
        if not seed_ptr:
            return None
        seed_check = self._read_uint32(seed_ptr + SEED_CHECK_OFFSET)
        if seed_check is None:
            return None
        offset = SEED_OFFSET_A if seed_check else SEED_OFFSET_B
        seed = self._read_uint32(seed_ptr + offset)
        return seed if seed else None

    def read_ui_state(self) -> UIState:
        state = UIState()
        if not self._ui_addr:
            return state
        data = self._read_bytes(self._ui_addr, 0x28)
        if data is None:
            return state
        state.inventory = bool(data[UI_INVENTORY])
        state.character = bool(data[UI_CHARACTER])
        state.skill_tree = bool(data[UI_SKILL_TREE])
        state.chat = bool(data[UI_CHAT])
        state.system_menu = bool(data[UI_SYSTEM_MENU])
        state.ingame_map = bool(data[UI_INGAME_MAP])
        state.quest = bool(data[UI_QUEST])
        state.waypoint = bool(data[UI_WAYPOINT])
        state.party = bool(data[UI_PARTY])
        return state

    def update(self):
        if not self.connected:
            return

        # 플레이어 유닛 먼저 (act_ptr 필요)
        self._read_player_unit()

        # 맵 시드 (act_ptr 기반)
        seed = self.read_map_seed()
        if seed is not None:
            self._player.map_seed = seed

        # UI 상태
        self._ui_state = self.read_ui_state()

        # 방 구조 (전체 맵)
        self._read_rooms()

        # 몬스터 + 오브젝트 + 아이템: HashTable 수집
        self._monsters.clear()
        self._objects.clear()
        self._items.clear()
        self._seen_unit_addrs: set[int] = set()

        # 1) HashTable (기본)
        self._read_unit_hash_table(
            self._hash_table_addr + HASH_MONSTER_OFFSET,
            self._on_monster_unit,
        )
        self._read_unit_hash_table(
            self._hash_table_addr + HASH_OBJECT_OFFSET,
            self._on_object_unit,
        )
        self._read_unit_hash_table(
            self._hash_table_addr + HASH_ITEM_OFFSET,
            self._on_item_unit,
        )

        # Room unit 리스트는 불안정하여 비활성화 (PresetUnit으로 대체)
        # self._read_room_units()

    def _read_player_unit(self):
        """act_ptr이 있는 진짜 플레이어 유닛을 찾음 (이전 세션 유닛 무시)."""
        best_addr = 0

        def find_active(addr):
            nonlocal best_addr
            unit_type = self._read_uint32(addr + UNIT_TYPE)
            if unit_type != 0:
                return
            act_ptr = self._read_uint64(addr + UNIT_ACT_PTR)
            inv_ptr = self._read_uint64(addr + UNIT_INVENTORY_PTR)
            if not inv_ptr:
                return
            # act_ptr이 있는 유닛 우선 (인게임 플레이어)
            if act_ptr:
                best_addr = addr

        self._read_unit_hash_table(
            self._hash_table_addr + HASH_PLAYER_OFFSET,
            find_active,
        )

        if not best_addr:
            return

        addr = best_addr
        act_ptr = self._read_uint64(addr + UNIT_ACT_PTR)
        path_ptr = self._read_uint64(addr + UNIT_PATH_PTR)

        union_ptr = self._read_uint64(addr + UNIT_UNION_PTR)
        if union_ptr:
            self._player.name = self._read_string(union_ptr, 16)

        if path_ptr:
            self._player.x = self._read_uint16(path_ptr + PATH_POS_X) or 0
            self._player.y = self._read_uint16(path_ptr + PATH_POS_Y) or 0

            room1_ptr = self._read_uint64(path_ptr + PATH_ROOM1_PTR)
            if room1_ptr:
                room2_ptr = self._read_uint64(room1_ptr + ROOM1_ROOM2_PTR)
                if room2_ptr:
                    level_ptr = self._read_uint64(room2_ptr + ROOM2_LEVEL_PTR)
                    if level_ptr:
                        self._player.area_id = self._read_uint32(level_ptr + LEVEL_ID) or 0

        if act_ptr:
            self._player_act_ptr = act_ptr
            self._player.act = self._read_uint32(act_ptr + ACT_ID) or 0
            misc_ptr = self._read_uint64(act_ptr + ACT_MISC_PTR)
            if misc_ptr:
                self._player.difficulty = self._read_uint8(misc_ptr + MISC_DIFFICULTY) or 0
                self._player.real_tomb_area = self._read_uint32(misc_ptr + MISC_REAL_TOMB) or 0

    # Level 구조체: Room2 리스트 포인터
    LEVEL_ROOM2_FIRST = 0x10  # uint64

    def _read_rooms(self):
        """Level → Room2 체인으로 전체 방 + PresetUnit 읽기."""
        self._rooms.clear()
        self._preset_units.clear()
        if not self._player_act_ptr:
            return

        # 1) Room1 체인에서 Level 포인터 수집
        levels_seen: set[int] = set()
        room1 = self._read_uint64(self._player_act_ptr + ACT_ROOM1_PTR)
        r1_visited = set()
        while room1 and room1 not in r1_visited and len(r1_visited) < 500:
            r1_visited.add(room1)
            r2 = self._read_uint64(room1 + ROOM1_ROOM2_PTR)
            if r2:
                level = self._read_uint64(r2 + ROOM2_LEVEL_PTR)
                if level:
                    levels_seen.add(level)
            room1 = self._read_uint64(room1 + ROOM1_NEXT_PTR)

        # 2) 각 Level에서 Room2 전체 체인 순회
        r2_visited: set[int] = set()
        for level in levels_seen:
            area = self._read_uint32(level + LEVEL_ID) or 0
            room2 = self._read_uint64(level + self.LEVEL_ROOM2_FIRST)
            while room2 and room2 not in r2_visited and len(r2_visited) < 500:
                r2_visited.add(room2)
                rx = self._read_uint32(room2 + ROOM2_POS_X)
                ry = self._read_uint32(room2 + ROOM2_POS_Y)
                rw = self._read_uint32(room2 + ROOM2_SIZE_X)
                rh = self._read_uint32(room2 + ROOM2_SIZE_Y)
                if rx and ry and rw and rh:
                    self._rooms.append(RoomInfo(x=rx, y=ry, w=rw, h=rh, area_id=area))
                    self._read_preset_units(room2, rx, ry, area)
                room2 = self._read_uint64(room2 + ROOM2_NEXT_PTR)

        # 3) Room2Near 실패한 타일 출구 → 공간 기반 fallback
        self._resolve_exit_destinations()

    def _read_preset_units(self, room2: int, rx: int, ry: int, area: int):
        """Room2의 PresetUnit 링크드 리스트 읽기."""
        preset = self._read_uint64(room2 + 0x98)
        visited = set()
        while preset and preset not in visited and len(visited) < 50:
            visited.add(preset)
            txt = self._read_uint32(preset + PRESET_TXT)
            px = self._read_uint32(preset + PRESET_POS_X)
            py = self._read_uint32(preset + PRESET_POS_Y)
            pu_type = self._read_uint32(preset + PRESET_TYPE)
            if txt is not None and px is not None and py is not None:
                dest_area = 0
                if (pu_type or 0) == PRESET_TYPE_TILE:
                    dest_area = self._find_dest_area(room2, area)
                self._preset_units.append(PresetUnitInfo(
                    x=rx * 5 + px, y=ry * 5 + py,
                    txt_file_no=txt, unit_type=pu_type or 0,
                    area_id=area, dest_area_id=dest_area,
                ))
            preset = self._read_uint64(preset + PRESET_NEXT)

    def _find_dest_area(self, room2: int, current_area: int) -> int:
        """Room2Near에서 현재 Area와 다른 인접 Area ID를 찾아 반환."""
        count = self._read_uint32(room2 + ROOM2_ROOMS_NEAR_COUNT)
        if not count or count > 20:
            return 0
        arr_ptr = self._read_uint64(room2 + ROOM2_ROOMS_NEAR_PTR)
        if not arr_ptr:
            return 0
        for i in range(count):
            near_r2 = self._read_uint64(arr_ptr + i * 8)
            if not near_r2:
                continue
            level_ptr = self._read_uint64(near_r2 + ROOM2_LEVEL_PTR)
            if not level_ptr:
                continue
            near_area = self._read_uint32(level_ptr + LEVEL_ID)
            if near_area and near_area != current_area:
                return near_area
        return 0

    def _resolve_exit_destinations(self):
        """Room2Near로 목적지를 못 찾은 타일 출구에 대해 공간적으로 인접 Area를 찾음."""
        unresolved = [pu for pu in self._preset_units
                      if pu.unit_type == PRESET_TYPE_TILE and pu.dest_area_id == 0]
        if not unresolved:
            return
        for pu in unresolved:
            best_dist = float('inf')
            best_area = 0
            for room in self._rooms:
                if room.area_id == pu.area_id:
                    continue
                # 출구와 방 경계 사이의 최소 거리
                cx = max(room.world_x, min(pu.x, room.world_x + room.world_w))
                cy = max(room.world_y, min(pu.y, room.world_y + room.world_h))
                dist = abs(pu.x - cx) + abs(pu.y - cy)
                if dist < best_dist:
                    best_dist = dist
                    best_area = room.area_id
            if best_area and best_dist < 150:
                pu.dest_area_id = best_area

    def _read_room_units(self):
        """모든 Room1의 unit 리스트를 읽어서 먼 방의 유닛도 수집."""
        if not self._player_act_ptr:
            return
        room1 = self._read_uint64(self._player_act_ptr + ACT_ROOM1_PTR)
        visited_rooms = set()
        while room1 and room1 not in visited_rooms and len(visited_rooms) < 500:
            visited_rooms.add(room1)
            unit_ptr = self._read_uint64(room1 + ROOM1_UNIT_FIRST)
            count = 0
            visited_units = set()
            while unit_ptr and unit_ptr not in visited_units and count < 50:
                visited_units.add(unit_ptr)
                count += 1
                if unit_ptr not in self._seen_unit_addrs:
                    self._seen_unit_addrs.add(unit_ptr)
                    unit_type = self._read_uint32(unit_ptr + UNIT_TYPE)
                    if unit_type is None or unit_type > 5:
                        break  # 잘못된 포인터
                    if unit_type == 1:
                        self._on_monster_unit(unit_ptr)
                    elif unit_type == 2:
                        self._on_object_unit(unit_ptr)
                unit_ptr = self._read_uint64(unit_ptr + UNIT_ROOM_NEXT_PTR)
            room1 = self._read_uint64(room1 + ROOM1_NEXT_PTR)

    def _read_unit_hash_table(self, addr: int, callback):
        for i in range(HASH_TABLE_SIZE):
            ptr = self._read_uint64(addr + i * 8)
            visited = set()
            while ptr and ptr not in visited:
                visited.add(ptr)
                if hasattr(self, '_seen_unit_addrs'):
                    self._seen_unit_addrs.add(ptr)
                callback(ptr)
                next_ptr = self._read_uint64(ptr + UNIT_NEXT_PTR)
                ptr = next_ptr if next_ptr else 0

    def _scan_stat_array(self, stat_arr: int, stat_count: int,
                         wanted: set[int]) -> dict[int, int]:
        """Stat 배열에서 원하는 stat ID만 추출."""
        result: dict[int, int] = {}
        if not stat_arr or not stat_count or stat_count > 500:
            return result
        data = self._read_bytes(stat_arr, stat_count * STAT_ENTRY_SIZE)
        if not data:
            return result
        for i in range(stat_count):
            off = i * STAT_ENTRY_SIZE
            if off + 8 > len(data):
                break
            sid = int.from_bytes(data[off + 2:off + 4], 'little')
            if sid in wanted:
                val = int.from_bytes(data[off + 4:off + 8], 'little', signed=True)
                result[sid] = val
        return result

    def _read_unit_stats(self, addr: int) -> dict[int, int]:
        """UnitAny → StatList → base/full 양쪽 Stat 배열에서 주요 스탯 읽기."""
        result: dict[int, int] = {}
        stat_list_ptr = self._read_uint64(addr + UNIT_STAT_LIST_PTR)
        if not stat_list_ptr:
            return result
        wanted = {STAT_LEVEL, STAT_FIRE_RES, STAT_LIGHTNING_RES,
                  STAT_COLD_RES, STAT_POISON_RES, STAT_PHYS_RES, STAT_MAGIC_RES}
        # base stats (0x30/0x38)
        arr = self._read_uint64(stat_list_ptr + STAT_LIST_BASE_STAT)
        cnt = self._read_uint16(stat_list_ptr + STAT_LIST_BASE_COUNT)
        result.update(self._scan_stat_array(arr, cnt, wanted))
        # full stats (0x88/0x90)
        arr = self._read_uint64(stat_list_ptr + STAT_LIST_FULL_STAT)
        cnt = self._read_uint16(stat_list_ptr + STAT_LIST_FULL_COUNT)
        result.update(self._scan_stat_array(arr, cnt, wanted))
        return result

    def _on_monster_unit(self, addr: int):
        unit_type = self._read_uint32(addr + UNIT_TYPE)
        if unit_type != 1:
            return

        mode = self._read_uint32(addr + UNIT_MODE)
        if mode == 0 or mode == 12:  # dead/inactive
            return

        txt_no = self._read_uint32(addr + UNIT_TXT_FILE_NO)
        if txt_no in MERCENARY_TXT_IDS:
            return
        path_ptr = self._read_uint64(addr + UNIT_PATH_PTR)
        if not path_ptr:
            return

        x = self._read_uint16(path_ptr + PATH_POS_X) or 0
        y = self._read_uint16(path_ptr + PATH_POS_Y) or 0

        is_unique = False
        is_champion = False
        is_super_unique = False
        is_boss = txt_no in BOSS_MONSTER_IDS
        enchants = []
        union_ptr = self._read_uint64(addr + UNIT_UNION_PTR)
        if union_ptr:
            flag = self._read_uint8(union_ptr + MONSTER_FLAG)
            if flag:
                is_champion = bool(flag & 0x02)
                is_unique = bool(flag & 0x04)
                is_super_unique = bool(flag & 0x08)
            enc_data = self._read_bytes(union_ptr + MONSTER_ENCHANTS, 9)
            if enc_data:
                enchants = [b for b in enc_data if b != 0]
        # 보스 Area에서 유니크/슈퍼유니크 → 보스 취급 (txtFileNo 불일치 대비)
        if not is_boss and self._player.area_id in BOSS_AREAS:
            if is_super_unique or is_unique:
                is_boss = True

        # 스탯 읽기 (유니크/보스만 — 성능)
        level = 0
        immunities = []
        if is_unique or is_super_unique or is_boss or is_champion:
            stats = self._read_unit_stats(addr)
            level = stats.get(STAT_LEVEL, 0)
            imm_map = [
                (STAT_FIRE_RES, "F"), (STAT_COLD_RES, "C"),
                (STAT_LIGHTNING_RES, "L"), (STAT_POISON_RES, "P"),
                (STAT_PHYS_RES, "S"), (STAT_MAGIC_RES, "M"),
            ]
            for sid, tag in imm_map:
                if stats.get(sid, 0) >= 100:
                    immunities.append(tag)

        self._monsters.append(MapMonsterInfo(
            x=x, y=y, txt_file_no=txt_no, mode=mode,
            is_unique=is_unique, is_champion=is_champion,
            is_super_unique=is_super_unique, is_boss=is_boss,
            level=level, immunities=immunities, enchants=enchants,
        ))

    def _on_object_unit(self, addr: int):
        unit_type = self._read_uint32(addr + UNIT_TYPE)
        if unit_type != 2:
            return

        txt_no = self._read_uint32(addr + UNIT_TXT_FILE_NO)
        mode = self._read_uint32(addr + UNIT_MODE)
        path_ptr = self._read_uint64(addr + UNIT_PATH_PTR)
        if not path_ptr:
            return

        # Objects use StaticPath
        x = self._read_uint32(path_ptr + STATIC_POS_X) or 0
        y = self._read_uint32(path_ptr + STATIC_POS_Y) or 0

        self._objects.append(MapObjectInfo(x=x, y=y, txt_file_no=txt_no, mode=mode))

    # Item quality offsets (ItemData)
    ITEM_QUALITY_OFFSET = 0x00  # uint32 in ItemData struct

    def _on_item_unit(self, addr: int):
        unit_type = self._read_uint32(addr + UNIT_TYPE)
        if unit_type != 4:
            return
        mode = self._read_uint32(addr + UNIT_MODE)
        if mode != 3 and mode != 5:  # 3=on ground, 5=dropping
            return
        txt_no = self._read_uint32(addr + UNIT_TXT_FILE_NO)
        if txt_no is None:
            return

        is_charm_rune = txt_no in CHARM_IDS or (ITEM_RUNE_BASE <= txt_no <= 652)
        is_base = txt_no in NOTABLE_BASE_ITEMS

        # 소켓 수 읽기 (참/룬이 아닌 아이템)
        sockets = 0
        if not is_charm_rune:
            sockets = self._read_item_sockets(addr)
            if sockets == 0 and not is_base:
                return  # 참/룬도 아니고 소켓도 없고 주요 베이스도 아니면 스킵

        path_ptr = self._read_uint64(addr + UNIT_PATH_PTR)
        if not path_ptr:
            return
        # Items use StaticPath
        x = self._read_uint32(path_ptr + STATIC_POS_X) or 0
        y = self._read_uint32(path_ptr + STATIC_POS_Y) or 0
        # 좌표가 0이거나 비정상이면 스킵 (인벤토리/스태시 잔여 데이터)
        if x == 0 or y == 0:
            return
        # 플레이어 근처만 (맨해튼 거리 200 이내)
        px, py = self._player.x, self._player.y
        if px and py and (abs(x - px) + abs(y - py)) > 200:
            return

        quality = 0
        union_ptr = self._read_uint64(addr + UNIT_UNION_PTR)
        if union_ptr:
            quality = self._read_uint32(union_ptr + self.ITEM_QUALITY_OFFSET) or 0

        self._items.append(MapItemInfo(
            x=x, y=y, txt_file_no=txt_no, quality=quality, sockets=sockets,
        ))

    def _read_item_sockets(self, addr: int) -> int:
        """아이템 StatList에서 소켓 수(stat 194) 읽기. base/full + 링크드 리스트 탐색."""
        wanted = {STAT_ITEM_NUMSOCKETS}
        stat_list_ptr = self._read_uint64(addr + UNIT_STAT_LIST_PTR)
        visited = set()
        while stat_list_ptr and stat_list_ptr not in visited and len(visited) < 5:
            visited.add(stat_list_ptr)
            # base stats (0x30/0x38)
            arr = self._read_uint64(stat_list_ptr + STAT_LIST_BASE_STAT)
            cnt = self._read_uint16(stat_list_ptr + STAT_LIST_BASE_COUNT)
            found = self._scan_stat_array(arr, cnt, wanted)
            if STAT_ITEM_NUMSOCKETS in found:
                return found[STAT_ITEM_NUMSOCKETS]
            # full stats (0x88/0x90)
            arr = self._read_uint64(stat_list_ptr + STAT_LIST_FULL_STAT)
            cnt = self._read_uint16(stat_list_ptr + STAT_LIST_FULL_COUNT)
            found = self._scan_stat_array(arr, cnt, wanted)
            if STAT_ITEM_NUMSOCKETS in found:
                return found[STAT_ITEM_NUMSOCKETS]
            # 다음 StatList로
            stat_list_ptr = self._read_uint64(stat_list_ptr + STAT_LIST_NEXT)
        return 0
