"""
맵핵 메모리 리더 진단/테스트 스크립트.

관리자 권한으로 실행 필요:
  cd D:\\Dev\\diablo_bot
  py src/maphack/test_memory.py
"""

import ctypes
import os
import sys
import time

# 프로젝트 루트를 sys.path에 추가
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from loguru import logger

from src.maphack.memory_reader import D2RMemoryReader
from src.maphack.area_data import AREA_NAMES, DIFFICULTY_NAMES, TOWN_AREAS


def check_admin():
    try:
        is_admin = ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        is_admin = False

    if is_admin:
        logger.info("[OK] 관리자 권한으로 실행 중")
    else:
        logger.error("[FAIL] 관리자 권한 필요! 관리자로 재실행하세요.")
    return is_admin


def check_pymem():
    try:
        import pymem
        logger.info("[OK] pymem 설치됨")
        return True
    except ImportError:
        logger.error("[FAIL] pymem 미설치: pip install pymem")
        return False


def test_connect(reader: D2RMemoryReader):
    logger.info("=" * 50)
    logger.info("D2R.exe 연결 시도...")
    ok = reader.connect()

    diag = reader.scan_diagnostics
    logger.info(f"  Base: {diag['base_addr']}")
    logger.info(f"  Size: {diag['base_size']}")
    logger.info(f"  스캔 에러: {diag['scan_errors']} 청크")

    logger.info("  패턴 스캔 결과:")
    for name, found in diag["patterns"].items():
        status = "FOUND" if found else "NOT FOUND"
        addr = diag["addresses"].get(name)
        logger.info(f"    {name:15s}: {status:10s} → {addr or 'N/A'}")

    if ok:
        logger.info("[OK] 연결 성공!")
    else:
        logger.error("[FAIL] 연결 실패 (패턴 미발견 → 버전 불일치 또는 권한 문제)")

    return ok


def test_player_data(reader: D2RMemoryReader):
    logger.info("=" * 50)
    logger.info("플레이어 데이터 읽기...")
    reader.update()

    p = reader.player
    area_name = AREA_NAMES.get(p.area_id, f"Unknown({p.area_id})")
    diff_name = DIFFICULTY_NAMES.get(p.difficulty, f"Unknown({p.difficulty})")
    is_town = p.area_id in TOWN_AREAS

    logger.info(f"  이름:     {p.name or '(읽기 실패)'}")
    logger.info(f"  좌표:     ({p.x}, {p.y})")
    logger.info(f"  Act:      {p.act + 1}")
    logger.info(f"  Area:     {area_name} (ID={p.area_id})")
    logger.info(f"  난이도:   {diff_name}")
    logger.info(f"  맵 시드:  0x{p.map_seed:08X} ({p.map_seed})")
    logger.info(f"  마을?     {is_town}")

    if p.x == 0 and p.y == 0:
        logger.warning("  → 좌표가 (0,0)인 경우: 게임 로비에 있거나 오프셋 문제")

    return p.x != 0 or p.y != 0


def test_ui_state(reader: D2RMemoryReader):
    logger.info("=" * 50)
    logger.info("UI 상태 읽기...")
    ui = reader.ui_state
    logger.info(f"  인벤토리: {ui.inventory}")
    logger.info(f"  캐릭터:   {ui.character}")
    logger.info(f"  스킬트리: {ui.skill_tree}")
    logger.info(f"  맵:       {ui.ingame_map}")
    logger.info(f"  ESC메뉴:  {ui.system_menu}")
    logger.info(f"  워프:     {ui.waypoint}")
    logger.info(f"  퀘스트:   {ui.quest}")
    logger.info(f"  파티:     {ui.party}")


def test_units(reader: D2RMemoryReader):
    logger.info("=" * 50)
    logger.info("유닛 데이터 읽기...")

    monsters = reader.monsters
    objects = reader.objects

    logger.info(f"  몬스터: {len(monsters)} 마리")
    uniques = [m for m in monsters if m.is_unique]
    if uniques:
        logger.info(f"    유니크/챔피언: {len(uniques)} 마리")
        for m in uniques[:5]:
            logger.info(f"      txtNo={m.txt_file_no} 위치=({m.x},{m.y}) enchants={m.enchants}")

    logger.info(f"  오브젝트: {len(objects)} 개")
    wps = [o for o in objects if o.is_waypoint]
    portals = [o for o in objects if o.is_portal]
    if wps:
        logger.info(f"    워프포인트: {len(wps)} 개")
        for w in wps:
            logger.info(f"      위치=({w.x},{w.y})")
    if portals:
        logger.info(f"    포탈: {len(portals)} 개")


def test_realtime(reader: D2RMemoryReader, duration: int = 10):
    logger.info("=" * 50)
    logger.info(f"실시간 모니터링 ({duration}초)...")
    logger.info("  게임 내에서 이동하면서 좌표 변화를 확인하세요.")

    prev_x, prev_y, prev_area = 0, 0, 0
    start = time.time()
    while time.time() - start < duration:
        reader.update()
        p = reader.player
        if p.x != prev_x or p.y != prev_y or p.area_id != prev_area:
            area_name = AREA_NAMES.get(p.area_id, f"?{p.area_id}")
            logger.info(f"  [{time.time()-start:.1f}s] ({p.x}, {p.y}) @ {area_name}")
            prev_x, prev_y, prev_area = p.x, p.y, p.area_id
        time.sleep(0.1)


def main():
    logger.remove()
    logger.add(sys.stderr, format="<green>{time:HH:mm:ss}</green> | {message}")

    logger.info("D2R 맵핵 메모리 리더 진단 도구")
    logger.info("=" * 50)

    # 1. 권한 체크
    if not check_admin():
        logger.info("")
        logger.info("해결 방법:")
        logger.info("  1. 터미널을 관리자 권한으로 실행")
        logger.info("  2. python -m src.maphack.test_memory")
        return

    # 2. pymem 체크
    if not check_pymem():
        return

    # 3. 연결 테스트
    reader = D2RMemoryReader()
    if not test_connect(reader):
        return

    # 4. 데이터 읽기 테스트
    test_player_data(reader)
    test_ui_state(reader)
    test_units(reader)

    # 5. 실시간 테스트
    try:
        test_realtime(reader, duration=15)
    except KeyboardInterrupt:
        logger.info("중단됨.")

    reader.disconnect()
    logger.info("=" * 50)
    logger.info("진단 완료!")


if __name__ == "__main__":
    main()
