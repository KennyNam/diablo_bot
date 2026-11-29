"""
D2R 전체 화면 투명 오버레이.

게임 화면 전체를 덮는 투명 윈도우. 이소메트릭 좌표 기반으로
몬스터, 워프포인트, 출구, 슈라인, 상자 등을 게임 화면 위에 직접 그림.

좌표 변환:
  screen_x = center + (dx - dy) * scale_x
  screen_y = center + (dx + dy) * scale_y
  scale_y = scale_x / 2  (이소메트릭 2:1 비율)
"""

import ctypes
import ctypes.wintypes
import math
import os
import sys

from PyQt6.QtCore import Qt, QTimer, QPointF, QRectF
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont,
    QPainterPath, QRadialGradient,
)
from PyQt6.QtWidgets import QApplication, QWidget

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.maphack.memory_reader import D2RMemoryReader, MapMonsterInfo, MapObjectInfo, MapItemInfo, PRESET_TYPE_TILE
from src.maphack.area_data import (
    AREA_NAMES, DIFFICULTY_NAMES, BOSS_AREAS, classify_object, QUEST_LABELS,
    TOWN_AREAS, AREA_LEVELS_HELL,
)


# ── 색상 ──────────────────────────────────
class C:
    PLAYER   = QColor(0, 255, 0, 255)
    MONSTER  = QColor(255, 60, 60, 220)
    UNIQUE   = QColor(255, 170, 0, 255)
    WAYPOINT = QColor(0, 200, 255, 255)
    PORTAL   = QColor(200, 100, 255, 255)
    EXIT     = QColor(255, 255, 0, 255)
    EXIT_UP  = QColor(100, 255, 100, 255)   # 위로 (이전 지역)
    EXIT_DN  = QColor(255, 140, 40, 255)    # 아래로 (다음 지역)
    BOSS     = QColor(255, 0, 0, 255)       # 퀘스트 보스
    SUPER_U  = QColor(255, 215, 0, 255)     # 슈퍼 유니크 (금색)
    CHAMPION = QColor(100, 150, 255, 255)   # 챔피언 (파란)
    CHARM    = QColor(0, 255, 0, 255)       # 참
    RUNE     = QColor(255, 165, 0, 255)     # 룬 (주황)
    BASE     = QColor(200, 200, 255, 255)   # 주요 베이스 아이템 (연보라)
    SHRINE   = QColor(100, 255, 100, 220)
    CHEST    = QColor(255, 215, 0, 220)
    OBJECT   = QColor(150, 150, 150, 80)
    INFO_BG  = QColor(0, 0, 0, 170)
    TEXT     = QColor(255, 255, 255, 230)
    TEXT_DIM = QColor(180, 180, 180, 200)


def _exit_label_and_color(current_area: int, dest_area: int) -> tuple[str, QColor]:
    """출구 목적지 Area ID로 라벨(이름+방향)과 색상을 결정."""
    if not dest_area:
        return "Exit", C.EXIT

    name = AREA_NAMES.get(dest_area, f"Area {dest_area}")
    # 마을이면 항상 ↑
    if dest_area in TOWN_AREAS:
        return f"{name}", C.EXIT_UP
    # Area ID 비교: 낮으면 ↑ (이전 지역), 높으면 ↓ (다음 지역)
    if dest_area < current_area:
        return f"{name}", C.EXIT_UP
    else:
        return f"{name}", C.EXIT_DN


def find_d2r_window() -> tuple[int, int, int, int] | None:
    user32 = ctypes.windll.user32
    hwnd = user32.FindWindowW(None, "Diablo II: Resurrected")
    if not hwnd:
        return None
    rect = ctypes.wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    pt = ctypes.wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    return pt.x, pt.y, rect.right, rect.bottom


class FullscreenOverlay(QWidget):

    def __init__(
        self,
        reader: D2RMemoryReader,
        scale_x: float = 20.0,
        update_ms: int = 50,
    ):
        super().__init__()
        self._reader = reader
        self._scale_x = scale_x
        self._scale_y = scale_x / 2   # 이소메트릭 2:1
        self._update_ms = update_ms
        self._player_screen_offset_y = -10  # 캘리브레이션 완료 값

        self._game_w = 1920
        self._game_h = 1080

        self._font = QFont("Consolas", 9)
        self._font_small = QFont("Consolas", 7)
        self._font_bold = QFont("Consolas", 10, QFont.Weight.Bold)

        self._setup_window()
        self._sync_game_window()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start(self._update_ms)

        self._sync_timer = QTimer(self)
        self._sync_timer.timeout.connect(self._sync_game_window)
        self._sync_timer.start(3000)

    def _setup_window(self):
        self.setWindowTitle("D2R Overlay")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

    def _sync_game_window(self):
        info = find_d2r_window()
        if info:
            gx, gy, self._game_w, self._game_h = info
            self.setGeometry(gx, gy, self._game_w, self._game_h)
            if not self.isVisible():
                self.show()
        else:
            # D2R 윈도우 없음 → 오버레이 숨기기 + 데이터 초기화
            if self.isVisible():
                self.hide()
            self._reader._player = type(self._reader._player)()
            self._reader._monsters.clear()
            self._reader._objects.clear()
            self._reader._items.clear()
            self._reader._rooms.clear()
            self._reader._preset_units.clear()

    def _on_tick(self):
        if not self.isVisible():
            return
        try:
            self._reader.update()
        except Exception:
            pass
        self.update()

    # ── 좌표 변환 ──────────────────────────────

    def _g2s(self, gx: int, gy: int, px: int, py: int) -> tuple[float, float]:
        """게임 좌표 → 화면 좌표."""
        dx = gx - px
        dy = gy - py
        sx = self._game_w / 2 + (dx - dy) * self._scale_x
        sy = self._game_h / 2 + (dx + dy) * self._scale_y + self._player_screen_offset_y
        return sx, sy

    def _on_screen(self, sx: float, sy: float, margin: float = 80) -> bool:
        return -margin < sx < self._game_w + margin and -margin < sy < self._game_h + margin

    # ── 렌더링 ──────────────────────────────────

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        p = self._reader.player
        if p.x == 0 and p.y == 0:
            self._draw_info(painter, p)
            painter.end()
            return

        # 레이어: 방 → preset → 오브젝트 → 아이템 → 몬스터 → 플레이어
        self._draw_rooms(painter, p.x, p.y, p.area_id)

        # PresetUnit (원거리 오브젝트 + 출구/워프)
        for pu in self._reader.preset_units:
            if pu.area_id == p.area_id:
                self._draw_preset(painter, pu, p.x, p.y, p.area_id)

        for obj in self._reader.objects:
            self._draw_object(painter, obj, p.x, p.y)

        for item in self._reader.items:
            self._draw_item(painter, item, p.x, p.y)

        for mon in self._reader.monsters:
            self._draw_monster(painter, mon, p.x, p.y)

        self._draw_player(painter)
        self._draw_exit_arrows(painter, p.x, p.y, p.area_id)
        self._draw_minimap(painter, p.x, p.y, p.area_id)

        painter.end()

    # ── 방 구조 (전체 맵) ──────────────────────

    def _draw_rooms(self, painter: QPainter, px: int, py: int, player_area: int):
        """Room 구조를 이소메트릭으로 그려서 전체 맵 표시."""
        for room in self._reader.rooms:
            # 현재 Area만 표시
            if room.area_id != player_area:
                continue

            # 방의 4 꼭지점 (서브타일 좌표)
            wx, wy = room.world_x, room.world_y
            ww, wh = room.world_w, room.world_h

            corners = [
                self._g2s(wx, wy, px, py),
                self._g2s(wx + ww, wy, px, py),
                self._g2s(wx + ww, wy + wh, px, py),
                self._g2s(wx, wy + wh, px, py),
            ]

            # 화면 밖이면 스킵
            all_off = all(
                c[0] < -500 or c[0] > self._game_w + 500 or
                c[1] < -500 or c[1] > self._game_h + 500
                for c in corners
            )
            if all_off:
                continue

            # 방 채우기 (반투명)
            painter.setPen(QPen(QColor(80, 120, 80, 100), 1))
            painter.setBrush(QBrush(QColor(40, 60, 40, 40)))
            path = QPainterPath()
            path.moveTo(QPointF(*corners[0]))
            for c in corners[1:]:
                path.lineTo(QPointF(*c))
            path.closeSubpath()
            painter.drawPath(path)

    # ── 플레이어 ──────────────────────────────

    def _draw_player(self, painter: QPainter):
        cx = self._game_w / 2
        cy = self._game_h / 2 + self._player_screen_offset_y
        s = 10
        pen = QPen(C.PLAYER, 2.5)
        painter.setPen(pen)
        painter.drawLine(QPointF(cx - s, cy), QPointF(cx + s, cy))
        painter.drawLine(QPointF(cx, cy - s), QPointF(cx, cy + s))

    # ── 몬스터 ──────────────────────────────

    def _draw_monster(self, painter: QPainter, m: MapMonsterInfo, px: int, py: int):
        sx, sy = self._g2s(m.x, m.y, px, py)
        if not self._on_screen(sx, sy):
            return

        if m.is_boss:
            # ★ 퀘스트 보스: 큰 빨간 별 + 강한 글로우
            s = 12
            color = C.BOSS
            self._draw_star(painter, sx, sy, s, color)
            g = QRadialGradient(sx, sy, s * 3)
            g.setColorAt(0, QColor(255, 0, 0, 70))
            g.setColorAt(1, QColor(255, 0, 0, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(g))
            painter.drawEllipse(QPointF(sx, sy), s * 3, s * 3)
            self._draw_monster_label(painter, sx, sy, s, m, color)
        elif m.is_super_unique:
            # ★ 슈퍼유니크: 금색 별
            s = 10
            color = C.SUPER_U
            self._draw_star(painter, sx, sy, s, color)
            g = QRadialGradient(sx, sy, s * 2.5)
            g.setColorAt(0, QColor(255, 215, 0, 50))
            g.setColorAt(1, QColor(255, 215, 0, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(g))
            painter.drawEllipse(QPointF(sx, sy), s * 2.5, s * 2.5)
            self._draw_monster_label(painter, sx, sy, s, m, color)
        elif m.is_unique:
            # ▲ 유니크(랜덤보스): 주황 삼각
            s = 8
            color = C.UNIQUE
            painter.setPen(QPen(color, 2))
            painter.setBrush(QBrush(QColor(255, 170, 0, 90)))
            tri = QPainterPath()
            tri.moveTo(sx, sy - s)
            tri.lineTo(sx - s, sy + s * 0.6)
            tri.lineTo(sx + s, sy + s * 0.6)
            tri.closeSubpath()
            painter.drawPath(tri)
            g = QRadialGradient(sx, sy, s * 2.5)
            g.setColorAt(0, QColor(255, 170, 0, 50))
            g.setColorAt(1, QColor(255, 170, 0, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(g))
            painter.drawEllipse(QPointF(sx, sy), s * 2.5, s * 2.5)
            self._draw_monster_label(painter, sx, sy, s, m, color)
        elif m.is_champion:
            # ◆ 챔피언: 파란 다이아
            s = 6
            color = C.CHAMPION
            painter.setPen(QPen(color, 2))
            painter.setBrush(QBrush(QColor(100, 150, 255, 90)))
            path = QPainterPath()
            path.moveTo(sx, sy - s); path.lineTo(sx + s, sy)
            path.lineTo(sx, sy + s); path.lineTo(sx - s, sy)
            path.closeSubpath()
            painter.drawPath(path)
        else:
            # ● 일반: 빨간 원
            s = 4
            painter.setPen(QPen(QColor(180, 0, 0), 1))
            painter.setBrush(QBrush(C.MONSTER))
            painter.drawEllipse(QPointF(sx, sy), s, s)

    def _draw_monster_label(self, painter: QPainter, sx: float, sy: float, s: float,
                            m: MapMonsterInfo, color: QColor):
        """유니크 이상 몬스터 옆에 레벨 + 면역 표시."""
        parts = []
        if m.level:
            parts.append(f"L{m.level}")
        if m.immunities:
            parts.append("/".join(m.immunities))
        if not parts:
            return
        label = " ".join(parts)
        painter.setFont(self._font_small)
        painter.setPen(QPen(color))
        painter.drawText(QPointF(sx + s + 4, sy + 4), label)

    # ── 바닥 아이템 ──────────────────────────────

    # 아이템 품질 → 색상
    _QUALITY_COLORS = {
        1: QColor(150, 150, 150, 255),  # inferior (회색)
        2: QColor(255, 255, 255, 255),  # normal (흰색)
        3: QColor(255, 255, 255, 255),  # superior (흰색)
        4: QColor(100, 100, 255, 255),  # magic (파랑)
        5: QColor(0, 200, 0, 255),      # set (녹색)
        6: QColor(255, 255, 100, 255),  # rare (노랑)
        7: QColor(200, 150, 50, 255),   # unique (금색)
        8: QColor(255, 160, 0, 255),    # crafted (주황)
    }

    def _draw_item(self, painter: QPainter, item: MapItemInfo, px: int, py: int):
        sx, sy = self._g2s(item.x, item.y, px, py)
        if not self._on_screen(sx, sy):
            return
        name = item.display_name
        if not name:
            return

        # 색상 결정
        if item.is_charm:
            color = C.CHARM
        elif item.is_rune:
            color = C.RUNE
        elif item.is_notable_base:
            color = C.BASE
        else:
            # 소켓 아이템: 품질별 색상
            color = self._QUALITY_COLORS.get(item.quality, QColor(255, 255, 255, 255))

        # 배경 박스 + 텍스트
        painter.setFont(self._font_bold)
        fm = painter.fontMetrics()
        tw = fm.horizontalAdvance(name)
        th = fm.height()
        bx, by = sx - tw / 2 - 3, sy - th - 6
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(0, 0, 0, 180)))
        painter.drawRoundedRect(QRectF(bx, by, tw + 6, th + 4), 3, 3)
        painter.setPen(QPen(color))
        painter.drawText(QPointF(bx + 3, by + th), name)

    # ── PresetUnit (원거리 + 출구) ──────────────

    def _draw_preset(self, painter: QPainter, pu, px: int, py: int, player_area: int = 0):
        sx, sy = self._g2s(pu.x, pu.y, px, py)
        if not self._on_screen(sx, sy, margin=2000):
            return

        if pu.unit_type == PRESET_TYPE_TILE:
            # 출구 타일: 목적지 이름 + 방향 색상
            label, color = _exit_label_and_color(player_area or pu.area_id, pu.dest_area_id)
            self._draw_diamond(painter, sx, sy, 12, color, label)
        elif pu.unit_type == 2:
            cat = classify_object(pu.txt_file_no)
            if cat == "waypoint":
                self._draw_diamond(painter, sx, sy, 9, C.WAYPOINT, "WP")
            elif cat == "portal":
                self._draw_circle(painter, sx, sy, 8, C.PORTAL, "Portal")
            elif cat == "shrine":
                self._draw_star(painter, sx, sy, 6, C.SHRINE, "")
            elif cat == "chest":
                self._draw_square(painter, sx, sy, 5, C.CHEST)

    # ── 오브젝트 ──────────────────────────────

    def _draw_object(self, painter: QPainter, o: MapObjectInfo, px: int, py: int):
        sx, sy = self._g2s(o.x, o.y, px, py)
        if not self._on_screen(sx, sy):
            return

        cat = o.category

        if cat == "waypoint":
            self._draw_diamond(painter, sx, sy, 9, C.WAYPOINT, "WP")
        elif cat == "portal":
            self._draw_circle(painter, sx, sy, 7, C.PORTAL, "Portal")
        elif cat == "exit":
            self._draw_diamond(painter, sx, sy, 7, C.EXIT, "Exit")
        elif cat == "shrine":
            self._draw_star(painter, sx, sy, 6, C.SHRINE, "Shrine")
        elif cat == "chest":
            self._draw_square(painter, sx, sy, 5, C.CHEST)
        else:
            # 미분류 오브젝트: 작은 회색 점 + ID
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(C.OBJECT))
            painter.drawEllipse(QPointF(sx, sy), 3, 3)

    # ── 화면 가장자리 방향 화살표 ──────────────

    def _draw_exit_arrows(self, painter: QPainter, px: int, py: int, player_area: int):
        """화면 밖의 출구를 가장자리에 화살표 + 이름 + 거리로 표시."""
        margin = 50  # 화면 가장자리 여백
        for pu in self._reader.preset_units:
            if pu.area_id != player_area or pu.unit_type != PRESET_TYPE_TILE:
                continue
            sx, sy = self._g2s(pu.x, pu.y, px, py)
            # 화면 안에 있으면 이미 다이아몬드로 표시되므로 스킵
            if self._on_screen(sx, sy, margin=0):
                continue

            label, color = _exit_label_and_color(player_area, pu.dest_area_id)
            # 거리 (서브타일)
            dist = int(((pu.x - px) ** 2 + (pu.y - py) ** 2) ** 0.5)

            # 화면 가장자리로 클램프
            cx = self._game_w / 2
            cy = self._game_h / 2
            dx = sx - cx
            dy = sy - cy
            if dx == 0 and dy == 0:
                continue
            # 화면 비율에 맞게 스케일
            scale_x = (self._game_w / 2 - margin) / max(abs(dx), 1)
            scale_y = (self._game_h / 2 - margin) / max(abs(dy), 1)
            scale = min(scale_x, scale_y, 1.0)
            ax = cx + dx * scale
            ay = cy + dy * scale

            # 화살표 방향 (각도)
            angle = math.atan2(dy, dx)

            # 화살표 삼각형
            s = 10
            p1x = ax + s * math.cos(angle)
            p1y = ay + s * math.sin(angle)
            p2x = ax + s * 0.7 * math.cos(angle + 2.5)
            p2y = ay + s * 0.7 * math.sin(angle + 2.5)
            p3x = ax + s * 0.7 * math.cos(angle - 2.5)
            p3y = ay + s * 0.7 * math.sin(angle - 2.5)

            painter.setPen(QPen(color, 2))
            painter.setBrush(QBrush(QColor(color.red(), color.green(), color.blue(), 180)))
            tri = QPainterPath()
            tri.moveTo(p1x, p1y)
            tri.lineTo(p2x, p2y)
            tri.lineTo(p3x, p3y)
            tri.closeSubpath()
            painter.drawPath(tri)

            # 라벨 (화살표 안쪽에)
            lx = ax - s * 1.5 * math.cos(angle)
            ly = ay - s * 1.5 * math.sin(angle)
            painter.setFont(self._font_small)
            painter.setPen(QPen(color))
            text = f"{label} ({dist})"
            fm = painter.fontMetrics()
            tw = fm.horizontalAdvance(text)
            # 텍스트 위치 조정 (화면 밖으로 나가지 않게)
            tx = max(4, min(lx - tw / 2, self._game_w - tw - 4))
            ty = max(12, min(ly + 4, self._game_h - 4))
            # 배경
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(0, 0, 0, 160)))
            painter.drawRoundedRect(QRectF(tx - 2, ty - 11, tw + 4, 14), 2, 2)
            painter.setPen(QPen(color))
            painter.drawText(QPointF(tx, ty), text)

    # ── 미니맵 (좌하단, 전체 던전 + 다른 Area 포함) ──

    def _draw_minimap(self, painter: QPainter, px: int, py: int, player_area: int):
        all_rooms = self._reader.rooms
        if not all_rooms:
            return

        # 현재 Area 방 + preset 위치 모두 포함하는 범위
        my_rooms = [r for r in all_rooms if r.area_id == player_area]
        if not my_rooms:
            return

        min_x = min(r.world_x for r in my_rooms)
        min_y = min(r.world_y for r in my_rooms)
        max_x = max(r.world_x + r.world_w for r in my_rooms)
        max_y = max(r.world_y + r.world_h for r in my_rooms)

        # preset 위치도 범위에 포함
        my_presets = [pu for pu in self._reader.preset_units if pu.area_id == player_area]
        if my_presets:
            min_x = min(min_x, min(pu.x for pu in my_presets))
            min_y = min(min_y, min(pu.y for pu in my_presets))
            max_x = max(max_x, max(pu.x for pu in my_presets))
            max_y = max(max_y, max(pu.y for pu in my_presets))

        # 플레이어 위치도 포함
        min_x = min(min_x, px)
        min_y = min(min_y, py)
        max_x = max(max_x, px)
        max_y = max(max_y, py)

        # 여백 추가
        pad = 10
        min_x -= pad
        min_y -= pad
        max_x += pad
        max_y += pad

        map_w = max_x - min_x
        map_h = max_y - min_y
        if map_w == 0 or map_h == 0:
            return

        # 미니맵 영역 (좌하단, 컴팩트)
        mm_w = 200
        mm_h = 180
        mm_margin = 10
        mm_x = mm_margin
        mm_y = self._game_h - mm_h - mm_margin - 130

        # 이소메트릭 스케일 (전체 맵이 여유있게 들어가도록)
        iso_w = (map_w + map_h) * 0.707
        iso_h = (map_w + map_h) * 0.5
        scale = min(mm_w / max(iso_w, 1), mm_h / max(iso_h, 1)) * 0.7
        mm_cx = mm_x + mm_w / 2
        mm_cy = mm_y + mm_h / 2
        center_x = (min_x + max_x) / 2
        center_y = (min_y + max_y) / 2

        def m2s(gx, gy):
            dx, dy = gx - center_x, gy - center_y
            return mm_cx + (dx - dy) * 0.707 * scale, mm_cy + (dx + dy) * 0.5 * scale

        # 배경
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(0, 0, 0, 180)))
        painter.drawRoundedRect(QRectF(mm_x, mm_y, mm_w, mm_h), 5, 5)

        # 방별 내용물 분류 → 방 색상 결정
        room_contents: dict[tuple[int,int], str] = {}  # (rx,ry) → best category
        priority = {"quest": 6, "exit_up": 5, "exit_dn": 5, "exit": 5, "waypoint": 4, "portal": 3, "chest": 2, "shrine": 1}
        for pu in self._reader.preset_units:
            if pu.area_id != player_area:
                continue
            # preset이 속한 방 찾기 (preset 좌표 → 방 타일 좌표)
            for room in my_rooms:
                if (room.world_x <= pu.x < room.world_x + room.world_w and
                    room.world_y <= pu.y < room.world_y + room.world_h):
                    key = (room.x, room.y)
                    if pu.unit_type == PRESET_TYPE_TILE:
                        if pu.dest_area_id and pu.dest_area_id < player_area:
                            cat = "exit_up"
                        elif pu.dest_area_id and pu.dest_area_id > player_area:
                            cat = "exit_dn"
                        else:
                            cat = "exit"
                    else:
                        cat = classify_object(pu.txt_file_no)
                    if cat != "other":
                        old = room_contents.get(key, "")
                        if priority.get(cat, 0) > priority.get(old, 0):
                            room_contents[key] = cat
                    elif pu.unit_type == 1:
                        if key not in room_contents:
                            room_contents[key] = "monster"
                    break

        # 방 그리기 (내용물에 따라 색상)
        room_colors = {
            "quest":    (QColor(255, 0, 255, 255),  QColor(200, 0, 200, 200)),
            "exit":     (QColor(255, 255, 0, 255),  QColor(200, 200, 0, 180)),
            "exit_up":  (QColor(100, 255, 100, 255), QColor(60, 200, 60, 180)),
            "exit_dn":  (QColor(255, 140, 40, 255),  QColor(200, 100, 20, 180)),
            "waypoint": (QColor(0, 220, 255, 255),  QColor(0, 150, 200, 180)),
            "portal":   (QColor(200, 100, 255, 255),QColor(150, 60, 200, 180)),
            "chest":    (QColor(255, 200, 0, 255),  QColor(200, 150, 0, 160)),
            "shrine":   (QColor(100, 255, 100, 255),QColor(60, 200, 60, 140)),
            "monster":  (QColor(255, 100, 100, 200),QColor(150, 40, 40, 100)),
        }
        default_pen = QColor(60, 120, 60, 150)
        default_fill = QColor(30, 60, 30, 50)

        for room in my_rooms:
            corners = [
                m2s(room.world_x, room.world_y),
                m2s(room.world_x + room.world_w, room.world_y),
                m2s(room.world_x + room.world_w, room.world_y + room.world_h),
                m2s(room.world_x, room.world_y + room.world_h),
            ]
            content = room_contents.get((room.x, room.y), "")
            if content:
                pen_c, fill_c = room_colors[content]
            else:
                pen_c, fill_c = default_pen, default_fill
            painter.setPen(QPen(pen_c, 1))
            painter.setBrush(QBrush(fill_c))
            path = QPainterPath()
            path.moveTo(QPointF(*corners[0]))
            for c in corners[1:]:
                path.lineTo(QPointF(*c))
            path.closeSubpath()
            painter.drawPath(path)

        # 중요 preset 마커 (방 위에 덮어그림)
        for pu in self._reader.preset_units:
            if pu.area_id != player_area:
                continue
            psx, psy = m2s(pu.x, pu.y)
            if not (mm_x - 10 <= psx <= mm_x + mm_w + 10 and mm_y - 10 <= psy <= mm_y + mm_h + 10):
                continue

            if pu.unit_type == PRESET_TYPE_TILE:
                label, color = _exit_label_and_color(player_area, pu.dest_area_id)
                s = 7
                painter.setPen(QPen(color, 2.5))
                painter.setBrush(QBrush(QColor(color.red(), color.green(), color.blue(), 220)))
                path = QPainterPath()
                path.moveTo(psx, psy - s); path.lineTo(psx + s, psy)
                path.lineTo(psx, psy + s); path.lineTo(psx - s, psy)
                path.closeSubpath()
                painter.drawPath(path)
                painter.setFont(self._font_small)
                painter.drawText(QPointF(psx + s + 2, psy + 3), label)
            elif pu.unit_type == 2:
                cat = classify_object(pu.txt_file_no)
                if cat == "waypoint":
                    s = 6
                    painter.setPen(QPen(C.WAYPOINT, 2.5))
                    painter.setBrush(QBrush(QColor(0, 200, 255, 220)))
                    path = QPainterPath()
                    path.moveTo(psx, psy - s); path.lineTo(psx + s, psy)
                    path.lineTo(psx, psy + s); path.lineTo(psx - s, psy)
                    path.closeSubpath()
                    painter.drawPath(path)
                    painter.setFont(self._font_small)
                    painter.drawText(QPointF(psx + s + 2, psy + 3), "WP")
                elif cat == "portal":
                    painter.setPen(QPen(C.PORTAL, 2.5))
                    painter.setBrush(QBrush(QColor(200, 100, 255, 220)))
                    painter.drawEllipse(QPointF(psx, psy), 5, 5)
                    painter.setFont(self._font_small)
                    painter.drawText(QPointF(psx + 7, psy + 3), "Portal")
            elif pu.unit_type == 2:
                cat2 = classify_object(pu.txt_file_no)
                if cat2 == "quest":
                    # 퀘스트 오브젝트: 마젠타 다이아 + 라벨
                    s = 7
                    painter.setPen(QPen(QColor(255, 0, 255), 2.5))
                    painter.setBrush(QBrush(QColor(255, 0, 255, 200)))
                    path2 = QPainterPath()
                    path2.moveTo(psx, psy - s); path2.lineTo(psx + s, psy)
                    path2.lineTo(psx, psy + s); path2.lineTo(psx - s, psy)
                    path2.closeSubpath()
                    painter.drawPath(path2)
                    label = QUEST_LABELS.get(pu.txt_file_no, "Quest")
                    painter.setFont(self._font_small)
                    painter.drawText(QPointF(psx + s + 2, psy + 3), label)

        # 플레이어 위치 (밝은 십자)
        ppx, ppy = m2s(px, py)
        painter.setPen(QPen(C.PLAYER, 2.5))
        s = 5
        painter.drawLine(QPointF(ppx - s, ppy), QPointF(ppx + s, ppy))
        painter.drawLine(QPointF(ppx, ppy - s), QPointF(ppx, ppy + s))

    # ── 도형 헬퍼 ──────────────────────────────

    def _draw_diamond(self, painter: QPainter, x: float, y: float, s: float, color: QColor, label: str = ""):
        """◆ 다이아몬드 + 라벨 + 글로우."""
        painter.setPen(QPen(color, 2.5))
        painter.setBrush(QBrush(QColor(color.red(), color.green(), color.blue(), 50)))
        path = QPainterPath()
        path.moveTo(x, y - s)
        path.lineTo(x + s, y)
        path.lineTo(x, y + s)
        path.lineTo(x - s, y)
        path.closeSubpath()
        painter.drawPath(path)
        # 글로우
        g = QRadialGradient(x, y, s * 2.5)
        g.setColorAt(0, QColor(color.red(), color.green(), color.blue(), 40))
        g.setColorAt(1, QColor(color.red(), color.green(), color.blue(), 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(g))
        painter.drawEllipse(QPointF(x, y), s * 2.5, s * 2.5)
        if label:
            painter.setFont(self._font_small)
            painter.setPen(QPen(color))
            painter.drawText(QPointF(x + s + 4, y + 4), label)

    def _draw_circle(self, painter: QPainter, x: float, y: float, s: float, color: QColor, label: str = ""):
        """○ 원 + 라벨."""
        painter.setPen(QPen(color, 2))
        painter.setBrush(QBrush(QColor(color.red(), color.green(), color.blue(), 50)))
        painter.drawEllipse(QPointF(x, y), s, s)
        if label:
            painter.setFont(self._font_small)
            painter.setPen(QPen(color))
            painter.drawText(QPointF(x + s + 3, y + 4), label)

    def _draw_star(self, painter: QPainter, x: float, y: float, s: float, color: QColor, label: str = ""):
        """✦ 별 모양 (4꼭지)."""
        painter.setPen(QPen(color, 1.5))
        painter.setBrush(QBrush(QColor(color.red(), color.green(), color.blue(), 80)))
        path = QPainterPath()
        # 4꼭지 별
        inner = s * 0.4
        for i in range(4):
            angle_out = math.radians(i * 90 - 90)
            angle_in = math.radians(i * 90 - 45)
            ox = x + s * math.cos(angle_out)
            oy = y + s * math.sin(angle_out)
            ix = x + inner * math.cos(angle_in)
            iy = y + inner * math.sin(angle_in)
            if i == 0:
                path.moveTo(ox, oy)
            else:
                path.lineTo(ox, oy)
            path.lineTo(ix, iy)
        path.closeSubpath()
        painter.drawPath(path)
        if label:
            painter.setFont(self._font_small)
            painter.setPen(QPen(color))
            painter.drawText(QPointF(x + s + 3, y + 4), label)

    def _draw_square(self, painter: QPainter, x: float, y: float, s: float, color: QColor):
        """■ 사각형 (작은 마커)."""
        painter.setPen(QPen(color, 1.5))
        painter.setBrush(QBrush(QColor(color.red(), color.green(), color.blue(), 100)))
        painter.drawRect(QRectF(x - s, y - s, s * 2, s * 2))

    # ── 정보 패널 ──────────────────────────────

    def _draw_info(self, painter: QPainter, p):
        margin = 8
        has_tomb = p.real_tomb_area > 0
        w, h = 340, (72 if has_tomb else 58)
        rect = QRectF(margin, margin, w, h)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(C.INFO_BG))
        painter.drawRoundedRect(rect, 5, 5)

        x0 = margin + 8
        y0 = margin

        # 1줄
        painter.setFont(self._font_bold)
        painter.setPen(QPen(C.TEXT))
        diff = DIFFICULTY_NAMES.get(p.difficulty, "?")
        painter.drawText(QPointF(x0, y0 + 14), f"{p.name or '---'}  [{diff}]")

        # 2줄: Area 이름 + alvl
        painter.setFont(self._font)
        area = AREA_NAMES.get(p.area_id, f"Area {p.area_id}")
        boss = BOSS_AREAS.get(p.area_id, "")
        alvl = AREA_LEVELS_HELL.get(p.area_id, 0) if p.difficulty == 2 else 0
        txt = f"Act{p.act+1} {area}"
        if alvl:
            txt += f" [alvl {alvl}]"
        if boss:
            txt += f" [{boss}]"
        painter.drawText(QPointF(x0, y0 + 30), txt)

        # 3줄
        painter.setFont(self._font_small)
        painter.setPen(QPen(C.TEXT_DIM))
        nm = len(self._reader.monsters)
        nu = sum(1 for m in self._reader.monsters if m.is_unique)
        no = len(self._reader.objects)
        nr = sum(1 for r in self._reader.rooms if r.area_id == p.area_id)
        painter.drawText(
            QPointF(x0, y0 + 44),
            f"({p.x},{p.y})  M:{nm}(U:{nu}) O:{no} R:{nr}",
        )

        # 4줄: 진짜 무덤 (Act2에서만)
        if has_tomb:
            tomb_name = AREA_NAMES.get(p.real_tomb_area, f"Area {p.real_tomb_area}")
            painter.setPen(QPen(C.EXIT))
            painter.drawText(QPointF(x0, y0 + 58), f"Real Tomb: {tomb_name} (ID:{p.real_tomb_area})")

    # ── 스케일 조정 ──────────────────────────────

    def set_scale(self, sx: float):
        self._scale_x = max(2.0, min(60.0, sx))
        self._scale_y = self._scale_x / 2


def run_overlay():
    reader = D2RMemoryReader()
    if not reader.connect():
        print("D2R.exe 연결 실패! 게임 실행 후 관리자 권한으로 재시도하세요.")
        return

    info = find_d2r_window()
    if info:
        print(f"D2R 윈도우: {info[2]}x{info[3]} at ({info[0]},{info[1]})")
    else:
        print("D2R 윈도우를 찾을 수 없음 — 기본 1920x1080")

    app = QApplication(sys.argv)
    overlay = FullscreenOverlay(reader, scale_x=3.3)
    overlay.show()

    print("오버레이 실행 중...")
    print("  좌표가 안 맞으면 overlay.py에서 scale_x 값 조정 (기본 20.0)")
    print("  값을 높이면 마커가 더 멀리, 낮추면 더 가까이 표시됩니다")

    try:
        app.exec()
    finally:
        reader.disconnect()


if __name__ == "__main__":
    run_overlay()
