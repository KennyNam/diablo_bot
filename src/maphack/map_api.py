"""
d2mapapi HTTP 서버 연동 클라이언트.

d2mapapi_httpd (localhost:8000) 에서 맵 데이터를 가져옴.
요청: GET http://localhost:8000/{seed}/{difficulty}/{areaId}
응답: CollisionMap JSON

사전 요구사항:
  1. 레거시 Diablo II (v1.11~1.13d) 설치
  2. d2mapapi_httpd.exe 빌드 또는 다운로드
  3. d2mapapi_httpd.exe [D2_설치경로] 실행
"""

import json
from dataclasses import dataclass, field

import requests
from loguru import logger


@dataclass
class Point:
    x: int = 0
    y: int = 0


@dataclass
class MapExit:
    offsets: list[Point] = field(default_factory=list)
    is_portal: bool = False


@dataclass
class CollisionMap:
    area_id: int = 0
    offset: Point = field(default_factory=Point)
    size_w: int = 0
    size_h: int = 0
    crop_x0: int = -1
    crop_y0: int = -1
    crop_x1: int = -1
    crop_y1: int = -1
    map_data: list[int] = field(default_factory=list)  # RLE encoded
    exits: dict[int, MapExit] = field(default_factory=dict)    # areaId → Exit
    npcs: dict[int, list[Point]] = field(default_factory=dict)  # npcId → positions
    objects: dict[int, list[Point]] = field(default_factory=dict)

    def decode_walkable(self) -> list[list[bool]]:
        """RLE → 2D walkable grid.

        mapData 포맷:
          -1 = 행 끝
          양수 = 해당 길이만큼 현재 상태 반복 (non-walkable ↔ walkable 교대)
        """
        w = max(self.crop_x1 - self.crop_x0, 0)
        h = max(self.crop_y1 - self.crop_y0, 0)
        if w == 0 or h == 0:
            return []

        grid = [[False] * w for _ in range(h)]
        y = 0
        x = 0
        walkable = False  # 첫 번째는 항상 non-walkable

        for v in self.map_data:
            if v < 0:
                y += 1
                x = 0
                walkable = False
                if y >= h:
                    break
                continue
            run = min(v, w - x)
            if walkable:
                for xi in range(x, x + run):
                    grid[y][xi] = True
            x += run
            walkable = not walkable

        return grid


class D2MapAPIClient:
    def __init__(self, host: str = "localhost", port: int = 8000):
        self._base_url = f"http://{host}:{port}"
        self._cache: dict[tuple[int, int, int], CollisionMap] = {}

    @property
    def available(self) -> bool:
        try:
            r = requests.get(f"{self._base_url}/0/0/1", timeout=1)
            return r.status_code in (200, 400, 404)
        except Exception:
            return False

    def get_map(
        self,
        seed: int,
        difficulty: int,
        area_id: int,
        use_cache: bool = True,
    ) -> CollisionMap | None:
        key = (seed, difficulty, area_id)
        if use_cache and key in self._cache:
            return self._cache[key]

        try:
            url = f"{self._base_url}/{seed}/{difficulty}/{area_id}"
            r = requests.get(url, timeout=5)
            if r.status_code != 200:
                logger.warning(f"d2mapapi 응답 오류: {r.status_code}")
                return None

            data = r.json()
            if "error" in data:
                logger.warning(f"d2mapapi 에러: {data['error']}")
                return None

            cmap = self._parse_collision_map(data, area_id)
            if use_cache:
                self._cache[key] = cmap
            return cmap

        except requests.ConnectionError:
            logger.error("d2mapapi_httpd에 연결할 수 없음 (서버가 실행 중인지 확인)")
            return None
        except Exception as e:
            logger.error(f"d2mapapi 요청 실패: {e}")
            return None

    def get_adjacent_maps(
        self,
        seed: int,
        difficulty: int,
        area_id: int,
    ) -> dict[int, CollisionMap]:
        """현재 지역과 인접 지역들의 맵을 한 번에 가져옴."""
        current = self.get_map(seed, difficulty, area_id)
        if current is None:
            return {}

        result = {area_id: current}
        for exit_area_id in current.exits:
            adj = self.get_map(seed, difficulty, exit_area_id)
            if adj:
                result[exit_area_id] = adj

        return result

    def clear_cache(self):
        self._cache.clear()

    @staticmethod
    def _parse_collision_map(data: dict, area_id: int) -> CollisionMap:
        cmap = CollisionMap(area_id=area_id)

        offset = data.get("offset", {})
        cmap.offset = Point(offset.get("x", 0), offset.get("y", 0))

        size = data.get("size", {})
        cmap.size_w = size.get("width", 0)
        cmap.size_h = size.get("height", 0)

        crop = data.get("crop", {})
        cmap.crop_x0 = crop.get("x0", -1)
        cmap.crop_y0 = crop.get("y0", -1)
        cmap.crop_x1 = crop.get("x1", -1)
        cmap.crop_y1 = crop.get("y1", -1)

        cmap.map_data = data.get("mapData", [])

        # exits: {"areaId": {"offsets": [{"x":..,"y":..}], "isPortal": bool}}
        for k, v in data.get("exits", {}).items():
            exit_id = int(k)
            offsets = [Point(p["x"], p["y"]) for p in v.get("offsets", [])]
            cmap.exits[exit_id] = MapExit(offsets=offsets, is_portal=v.get("isPortal", False))

        # npcs: {"npcId": [{"x":..,"y":..}]}
        for k, v in data.get("npcs", {}).items():
            cmap.npcs[int(k)] = [Point(p["x"], p["y"]) for p in v]

        # objects: {"objId": [{"x":..,"y":..}]}
        for k, v in data.get("objects", {}).items():
            cmap.objects[int(k)] = [Point(p["x"], p["y"]) for p in v]

        return cmap
