"""게임 내에서 실행: 오브젝트/계단 ID 조사 + Room unit 오프셋 검증."""
import os, sys, struct
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import pymem, pymem.process

pm = pymem.Pymem('D2R.exe')
ht_addr = 0x7FF6F5EA9430

for i in range(128):
    ptr = pm.read_ulonglong(ht_addr + i * 8)
    if ptr and pm.read_uint(ptr) == 0:
        inv = pm.read_ulonglong(ptr + 0x90)
        if not inv: continue
        act_ptr = pm.read_ulonglong(ptr + 0x20)
        path = pm.read_ulonglong(ptr + 0x38)
        if not act_ptr or not path: continue
        px = pm.read_ushort(path + 0x02)
        py = pm.read_ushort(path + 0x06)
        print(f"Player: ({px},{py}) actPtr=0x{act_ptr:X}")

        # 1) 모든 오브젝트 txtNo
        print("\n=== Objects (HashTable) ===")
        obj_base = ht_addr + 0x100 * 8
        by_txt = {}
        for i2 in range(128):
            p2 = pm.read_ulonglong(obj_base + i2 * 8)
            seen = set()
            while p2 and p2 not in seen:
                seen.add(p2)
                if pm.read_uint(p2) == 2:
                    txt = pm.read_uint(p2 + 0x04)
                    mode = pm.read_uint(p2 + 0x0C)
                    pth = pm.read_ulonglong(p2 + 0x38)
                    ox, oy = 0, 0
                    if pth:
                        ox = pm.read_uint(pth + 0x10)
                        oy = pm.read_uint(pth + 0x14)
                    if txt not in by_txt:
                        by_txt[txt] = []
                    by_txt[txt].append((ox, oy, mode))
                p2 = pm.read_ulonglong(p2 + 0x150)

        for txt in sorted(by_txt.keys()):
            items = by_txt[txt]
            print(f"  txtNo={txt:4d} count={len(items):2d} modes={set(m for _,_,m in items)}")

        # 2) Room1 구조체 덤프 (unit list 오프셋 찾기)
        print("\n=== Room1 unit list 오프셋 검증 ===")
        room1 = pm.read_ulonglong(act_ptr + 0x18)
        if room1:
            # room1 전체를 0xC0까지 덤프
            data = pm.read_bytes(room1, 0xC0)
            for off in range(0, 0xC0, 8):
                val = struct.unpack_from('<Q', data, off)[0]
                tag = ""
                if val > 0x10000 and val < 0x7FFFFFFFFFFF:
                    try:
                        first4 = pm.read_uint(val)
                        if first4 in (0,1,2,3,4):
                            tag = f" → unitType={first4} [UNIT!]"
                        else:
                            # room2 체크
                            try:
                                r2test = pm.read_ulonglong(val + 0x18)
                                if r2test > 0x10000:
                                    rxtest = pm.read_uint(r2test + 0x60)
                                    if 1000 < rxtest < 60000:
                                        tag = f" → room pos=({rxtest},...) [NEXT ROOM]"
                            except: pass
                            if not tag:
                                tag = f" → [{first4}]"
                    except:
                        tag = " [read fail]"
                elif val == 0:
                    tag = " [null]"
                elif val < 100:
                    tag = f" [small={val}]"
                print(f"  +0x{off:02X}: 0x{val:016X}{tag}")

        break

pm.close_process()
