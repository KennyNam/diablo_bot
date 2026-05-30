"""
D2R 프로세스 메모리 읽기 모듈.

D2RMH (MIT License, soarqin) 의 오프셋/구조체 정보를 참고하여 Python으로 포팅.
메모리를 읽기만 하며, 쓰기/주입/후킹은 하지 않음.
"""

import struct
from dataclasses import dataclass, field

import pymem
import pymem.process
from loguru import logger


# ── D2R 구조체 오프셋 ──────────────────────────────────

# UnitAny offsets
UNIT_TYPE = 0x00        # uint32
UNIT_TXT_FILE_NO = 0x04 # uint32
UNIT_ID = 0x08          # uint32
UNIT_MODE = 0x0C        # uint32
UNIT_UNION_PTR = 0x10   # uint64 (PlayerData/MonsterData/...)
UNIT_ACT_PTR = 0x20     # uint64
UNIT_PATH_PTR = 0x38    # uint64
UNIT_STAT_LIST_PTR = 0x88  # uint64
UNIT_INVENTORY_PTR = 0x90  # uint64
UNIT_NEXT_PTR = -1      # calculated per struct size

# DynamicPath offsets (player/monster)
PATH_POS_X = 0x02       # uint16
PATH_POS_Y = 0x06       # uint16
PATH_ROOM1_PTR = 0x20   # uint64

# DrlgAct offsets
ACT_SEED = 0x14         # uint32 (at 0x14 in 32bit, but struct shows 0x04 after 3*uint64 unk)
ACT_ROOM1_PTR = 0x20    # uint64
ACT_ID = 0x28           # uint32
ACT_MISC_PTR = 0x78     # uint64

# DrlgRoom1 offsets
ROOM1_ROOM2_PTR = 0x18  # uint64

# DrlgRoom2 offsets
ROOM2_LEVEL_PTR = 0x90  # uint64

# Difficulty offset from DrlgMisc
MISC_DIFFICULTY = 0x830  # uint8
MISC_REAL_TOMB = 0x120   # uint32

# Level ID offset from DrlgLevel
LEVEL_ID = 0x1F8         # uint32

# Map seed reading (obfuscated)
SEED_CHECK_OFFSET = 0x110
SEED_OFFSET_A = 0x840
SEED_OFFSET_B = 0x10C0

# UnitHashTable: 0x80 entries (128), each 8 bytes (pointer)
HASH_TABLE_SIZE = 0x80
HASH_PLAYER_OFFSET = 0x00
HASH_MONSTER_OFFSET = 0x80 * 8
HASH_OBJECT_OFFSET = 0x100 * 8
HASH_ITEM_OFFSET = 0x200 * 8

# Pattern signatures for finding base addresses
PATTERNS = {
    "hashTable": (
        bytes([0x48, 0x03, 0xC7, 0x49, 0x8B, 0x8C, 0xC6]),
        bytes([0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF]),
        7,  # offset to read relative address
    ),
    "ui": (
        bytes([0x48, 0x89, 0x45, 0xB7, 0x4C, 0x8D, 0x35]),
        bytes([0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF]),
        7,
    ),
    "expansion": (
        bytes([0x48, 0x8B, 0x05, 0x00, 0x00, 0x00, 0x00, 0x48, 0x8B, 0xD9, 0xF3, 0x0F, 0x10, 0x50]),
        bytes([0xFF, 0xFF, 0xFF, 0x00, 0x00, 0x00, 0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF]),
        3,
    ),
    "mapSeed": (
        bytes([0x41, 0x8B, 0xF9, 0x48, 0x8D, 0x0D]),
        bytes([0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF]),
        6,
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
    hp: int = 0
    max_hp: int = 0
    mp: int = 0
    max_mp: int = 0
    level: int = 0
    map_seed: int = 0


@dataclass
class MapMonsterInfo:
    x: int = 0
    y: int = 0
    txt_file_no: int = 0
    mode: int = 0
    is_unique: bool = False


@dataclass
class MapObjectInfo:
    x: int = 0
    y: int = 0
    txt_file_no: int = 0
    mode: int = 0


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

        self._player = PlayerInfo()
        self._monsters: list[MapMonsterInfo] = []
        self._objects: list[MapObjectInfo] = []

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
    def connected(self) -> bool:
        return self._pm is not None and self._hash_table_addr != 0

    def connect(self) -> bool:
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
        except Exception as e:
            logger.error(f"Failed to attach to D2R.exe: {e}")
            return False

    def disconnect(self):
        if self._pm:
            self._pm.close_process()
            self._pm = None

    # ── 패턴 스캔 ──────────────────────────────────

    def _scan_patterns(self):
        """메모리에서 패턴을 검색하여 주요 주소를 찾음 (청크 단위로 읽기)"""
        chunk_size = 0x100000  # 1MB chunks
        mem = bytearray()
        for offset in range(0, self._base_size, chunk_size):
            size = min(chunk_size, self._base_size - offset)
            try:
                chunk = self._pm.read_bytes(self._base_addr + offset, size)
                mem.extend(chunk)
            except Exception:
                mem.extend(b"\x00" * size)
        mem = bytes(mem)
        logger.info(f"Memory scanned: {len(mem)} bytes")

        # hashTable
        off = self._search_pattern(mem, *PATTERNS["hashTable"][:2])
        if off != -1:
            rel = struct.unpack_from("<i", mem, off + PATTERNS["hashTable"][2])[0]
            self._hash_table_addr = self._base_addr + rel
            logger.info(f"HashTable: 0x{self._hash_table_addr:X}")

        # UI
        off = self._search_pattern(mem, *PATTERNS["ui"][:2])
        if off != -1:
            rel = struct.unpack_from("<i", mem, off + PATTERNS["ui"][2])[0]
            self._ui_addr = self._base_addr + off + 11 + rel
            logger.info(f"UI: 0x{self._ui_addr:X}")

        # expansion
        off = self._search_pattern(mem, *PATTERNS["expansion"][:2])
        if off != -1:
            rel = struct.unpack_from("<i", mem, off + PATTERNS["expansion"][2])[0]
            self._expansion_addr = self._base_addr + off + 7 + rel
            logger.info(f"Expansion: 0x{self._expansion_addr:X}")

        # mapSeed
        off = self._search_pattern(mem, *PATTERNS["mapSeed"][:2])
        if off != -1:
            rel = struct.unpack_from("<i", mem, off + PATTERNS["mapSeed"][2])[0]
            self._map_seed_addr = self._base_addr + off + 0xEA + rel
            logger.info(f"MapSeed: 0x{self._map_seed_addr:X}")

    @staticmethod
    def _search_pattern(mem: bytes, pattern: bytes, mask: bytes) -> int:
        plen = len(pattern)
        for i in range(len(mem) - plen):
            match = True
            for j in range(plen):
                if (mem[i + j] & mask[j]) != (pattern[j] & mask[j]):
                    match = False
                    break
            if match:
                return i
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

    def _read_string(self, addr: int, size: int = 16) -> str:
        try:
            data = self._pm.read_bytes(addr, size)
            return data.split(b"\x00")[0].decode("utf-8", errors="ignore")
        except Exception:
            return ""

    # ── 게임 데이터 읽기 ──────────────────────────────

    def read_map_seed(self) -> int | None:
        """난독화된 맵 시드 읽기"""
        if not self._map_seed_addr:
            return None

        seed_ptr = self._read_uint64(self._map_seed_addr)
        if not seed_ptr:
            return None

        seed_check = self._read_uint32(seed_ptr + SEED_CHECK_OFFSET)
        if seed_check is None:
            return None

        offset = SEED_OFFSET_A if seed_check else SEED_OFFSET_B
        seed = self._read_uint32(seed_ptr + offset)
        return seed

    def update(self):
        """전체 게임 상태 업데이트"""
        if not self.connected:
            return

        # 맵 시드
        seed = self.read_map_seed()
        if seed is not None:
            self._player.map_seed = seed

        # 플레이어 유닛 읽기
        self._read_player_unit()

        # 몬스터 읽기
        self._monsters.clear()
        self._read_unit_hash_table(
            self._hash_table_addr + HASH_MONSTER_OFFSET,
            self._on_monster_unit,
        )

        # 오브젝트 읽기
        self._objects.clear()
        self._read_unit_hash_table(
            self._hash_table_addr + HASH_OBJECT_OFFSET,
            self._on_object_unit,
        )

    def _read_player_unit(self):
        """UnitHashTable에서 플레이어 유닛 찾기"""
        def on_player(addr):
            unit_type = self._read_uint32(addr + UNIT_TYPE)
            if unit_type != 0:  # 0 = player
                return

            unit_id = self._read_uint32(addr + UNIT_ID)
            act_ptr = self._read_uint64(addr + UNIT_ACT_PTR)
            path_ptr = self._read_uint64(addr + UNIT_PATH_PTR)
            inv_ptr = self._read_uint64(addr + UNIT_INVENTORY_PTR)

            if not unit_id or not act_ptr or not inv_ptr:
                return

            # Player name
            union_ptr = self._read_uint64(addr + UNIT_UNION_PTR)
            if union_ptr:
                self._player.name = self._read_string(union_ptr, 16)

            # Position from DynamicPath
            if path_ptr:
                self._player.x = self._read_uint16(path_ptr + PATH_POS_X) or 0
                self._player.y = self._read_uint16(path_ptr + PATH_POS_Y) or 0

                # Room → Level ID
                room1_ptr = self._read_uint64(path_ptr + PATH_ROOM1_PTR)
                if room1_ptr:
                    room2_ptr = self._read_uint64(room1_ptr + ROOM1_ROOM2_PTR)
                    if room2_ptr:
                        level_ptr = self._read_uint64(room2_ptr + ROOM2_LEVEL_PTR)
                        if level_ptr:
                            self._player.area_id = self._read_uint32(level_ptr + LEVEL_ID) or 0

            # Act info
            if act_ptr:
                self._player.act = self._read_uint32(act_ptr + ACT_ID) or 0
                misc_ptr = self._read_uint64(act_ptr + ACT_MISC_PTR)
                if misc_ptr:
                    self._player.difficulty = self._read_uint8(misc_ptr + MISC_DIFFICULTY) or 0

        self._read_unit_hash_table(
            self._hash_table_addr + HASH_PLAYER_OFFSET,
            on_player,
        )

    def _read_unit_hash_table(self, addr: int, callback):
        """UnitHashTable 순회"""
        for i in range(HASH_TABLE_SIZE):
            ptr = self._read_uint64(addr + i * 8)
            while ptr:
                callback(ptr)
                # UnitAny.nextPtr - need to find the offset
                # From struct: nextPtr is after many fields
                # UnitAny total size calculation from struct:
                # last fields before nextPtr: skillPtr at some offset, then unk6[9], then nextPtr
                # Let's read it at the known offset
                next_ptr = self._read_uint64(ptr + 0x150)  # approximate, may need adjustment
                if next_ptr == ptr:
                    break
                ptr = next_ptr if next_ptr else 0

    def _on_monster_unit(self, addr: int):
        unit_type = self._read_uint32(addr + UNIT_TYPE)
        if unit_type != 1:  # 1 = monster
            return

        mode = self._read_uint32(addr + UNIT_MODE)
        if mode == 0 or mode == 12:  # dead or inactive
            return

        txt_no = self._read_uint32(addr + UNIT_TXT_FILE_NO)
        path_ptr = self._read_uint64(addr + UNIT_PATH_PTR)
        if not path_ptr:
            return

        x = self._read_uint16(path_ptr + PATH_POS_X) or 0
        y = self._read_uint16(path_ptr + PATH_POS_Y) or 0

        union_ptr = self._read_uint64(addr + UNIT_UNION_PTR)
        is_unique = False
        if union_ptr:
            flag = self._read_uint8(union_ptr + 0x1A)  # MonsterData.flag offset
            if flag:
                is_unique = (flag & 0x0E) != 0

        self._monsters.append(MapMonsterInfo(x=x, y=y, txt_file_no=txt_no, mode=mode, is_unique=is_unique))

    def _on_object_unit(self, addr: int):
        unit_type = self._read_uint32(addr + UNIT_TYPE)
        if unit_type != 2:  # 2 = object
            return

        txt_no = self._read_uint32(addr + UNIT_TXT_FILE_NO)
        mode = self._read_uint32(addr + UNIT_MODE)
        path_ptr = self._read_uint64(addr + UNIT_PATH_PTR)
        if not path_ptr:
            return

        # Objects use StaticPath (x at offset 0x10, y at 0x14)
        x = self._read_uint32(path_ptr + 0x10) or 0
        y = self._read_uint32(path_ptr + 0x14) or 0

        self._objects.append(MapObjectInfo(x=x, y=y, txt_file_no=txt_no, mode=mode))
