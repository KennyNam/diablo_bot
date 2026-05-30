"""자동 캡처 디버깅 — 출구/방/유닛 전부 표시 + 좌표 정보."""
import ctypes
import ctypes.wintypes
import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import mss
from PIL import Image, ImageDraw

from src.maphack.memory_reader import D2RMemoryReader
from src.maphack.area_data import AREA_NAMES


def find_d2r_window():
    user32 = ctypes.windll.user32
    hwnd = user32.FindWindowW(None, "Diablo II: Resurrected")
    if not hwnd:
        return None
    rect = ctypes.wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    pt = ctypes.wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    return {"left": pt.x, "top": pt.y, "width": rect.right, "height": rect.bottom}


def main():
    reader = D2RMemoryReader()
    if not reader.connect():
        print("D2R.exe 연결 실패!")
        return

    out_dir = os.path.join(os.path.dirname(__file__), "..", "..", "docs")
    sx, sy, oy = 3.3, 1.65, -10

    print("1초 후 캡처...")
    time.sleep(1)

    win = find_d2r_window()
    if not win:
        print("D2R 윈도우 없음")
        return

    with mss.mss() as sct:
        shot = sct.grab(win)
        img = Image.frombytes("RGB", (shot.width, shot.height), shot.rgb)

    reader.update()
    p = reader.player
    if p.x == 0 and p.y == 0:
        print("게임 밖")
        return

    draw = ImageDraw.Draw(img)
    W, H = win["width"], win["height"]
    cx, cy = W / 2, H / 2

    def g2s(gx, gy):
        dx, dy = gx - p.x, gy - p.y
        return cx + (dx - dy) * sx, cy + (dx + dy) * sy + oy

    # ── 전체 방 (확대 없이 전부 표시) ──
    print(f"\nPlayer: ({p.x},{p.y}) area={p.area_id}")
    print(f"Rooms: {len(reader.rooms)}, Exits: {len(reader.exits)}")
    print(f"Monsters: {len(reader.monsters)}, Objects: {len(reader.objects)}")

    for room in reader.rooms:
        color = (80, 200, 80) if room.area_id == p.area_id else (200, 80, 80)
        corners = [
            g2s(room.world_x, room.world_y),
            g2s(room.world_x + room.world_w, room.world_y),
            g2s(room.world_x + room.world_w, room.world_y + room.world_h),
            g2s(room.world_x, room.world_y + room.world_h),
        ]
        draw.polygon(corners, outline=color)
        # 방 area_id 표시
        center = g2s(room.world_x + room.world_w // 2, room.world_y + room.world_h // 2)
        draw.text(center, f"a{room.area_id}", fill=color)

    # ── 출구 ──
    for ex in reader.exits:
        esx, esy = g2s(ex.x, ex.y)
        name = AREA_NAMES.get(ex.target_area, f"Area {ex.target_area}")
        s = 15
        draw.polygon([(esx, esy-s), (esx+s, esy), (esx, esy+s), (esx-s, esy)], outline=(255, 255, 0), width=3)
        draw.text((esx+s+4, esy-8), f"EXIT: {name}", fill=(255, 255, 0))
        print(f"  Exit → {name} at ({ex.x},{ex.y}) screen=({esx:.0f},{esy:.0f})")

    # ── 인접 Area 경계 방 표시 (디버깅) ──
    # 현재 Area 방과 다른 Area 방 사이의 경계를 빨간선으로
    my_rooms = [r for r in reader.rooms if r.area_id == p.area_id]
    other_rooms = [r for r in reader.rooms if r.area_id != p.area_id and r.area_id != 0]
    for other in other_rooms:
        # 다른 Area 방 전체를 빨간색으로 채움
        corners = [
            g2s(other.world_x, other.world_y),
            g2s(other.world_x + other.world_w, other.world_y),
            g2s(other.world_x + other.world_w, other.world_y + other.world_h),
            g2s(other.world_x, other.world_y + other.world_h),
        ]
        draw.polygon(corners, outline=(255, 50, 50), width=2)
        center = g2s(other.world_x + other.world_w // 2, other.world_y + other.world_h // 2)
        a_name = AREA_NAMES.get(other.area_id, f"a{other.area_id}")
        draw.text(center, a_name, fill=(255, 100, 100))
        print(f"  Other area room: {a_name} at tile({other.x},{other.y}) world({other.world_x},{other.world_y})")

    # ── 몬스터 ──
    for m in reader.monsters:
        msx, msy = g2s(m.x, m.y)
        color = (255, 165, 0) if m.is_unique else (255, 50, 50)
        r = 6
        draw.ellipse([(msx-r, msy-r), (msx+r, msy+r)], outline=color, width=2)

    # ── 오브젝트 ──
    for o in reader.objects:
        osx, osy = g2s(o.x, o.y)
        draw.rectangle([(osx-4, osy-4), (osx+4, osy+4)], outline=(150, 150, 150), width=1)

    # ── 플레이어 ──
    pcx, pcy = cx, cy + oy
    draw.line([(pcx-15, pcy), (pcx+15, pcy)], fill=(0, 255, 0), width=3)
    draw.line([(pcx, pcy-15), (pcx, pcy+15)], fill=(0, 255, 0), width=3)

    # 정보
    draw.text((10, 10), f"Player:({p.x},{p.y}) area={p.area_id} rooms={len(reader.rooms)} exits={len(reader.exits)} mon={len(reader.monsters)} obj={len(reader.objects)}", fill=(255,255,255))

    fname = os.path.join(out_dir, "cal_debug.png")
    img.save(fname)
    print(f"\n저장: {fname}")

    reader.disconnect()


if __name__ == "__main__":
    main()
