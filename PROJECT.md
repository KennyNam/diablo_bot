# D2R Maphack Overlay

## 1. 프로젝트 개요

Diablo II: Resurrected(D2R)의 프로세스 메모리를 **읽기 전용**으로 읽어, 게임 화면 위에 투명 오버레이를 띄워 몬스터, 오브젝트, 출구, 아이템 등의 위치를 실시간으로 표시하는 맵핵 프로젝트이다.

게임 코드를 수정하거나 DLL을 주입하지 않는다. Windows `ReadProcessMemory` API를 통해 메모리를 읽기만 하며, PyQt6 투명 창으로 게임 위에 정보를 그릴 뿐이다.

> **주의**: 본 프로젝트는 역공학 학습 및 연구 목적으로 제작되었다. 블리자드 EULA/ToS에 의해 서드파티 도구 사용은 금지되어 있으며, 실제 배틀넷 서버에서의 사용은 본인 책임이다.

---

## 2. 주요 기능

### 화면 오버레이 (게임 위 투명 창)
- 몬스터 위치 마커 (일반/챔피언/유니크/슈퍼유니크/퀘스트 보스 등급별 차등 표시)
- 유니크 이상 몬스터의 레벨, 면역 속성 텍스트 표시
- 오브젝트 마커: 워프포인트(WP), 포탈, 슈라인, 상자, 퀘스트 오브젝트
- 출구(Exit) 다이아몬드 마커 + 목적지 Area 이름 + 방향 색상
- 바닥 아이템 표시: 참(Charm), 룬(Rune), 주요 베이스 아이템, 소켓 수
- 전체 던전 방(Room) 구조 이소메트릭 렌더링

### 미니맵 (좌하단 200x180px)
- 현재 Area의 전체 던전 레이아웃을 축소 이소메트릭 뷰로 표시
- 방별 색상 코딩 (워프포인트=하늘색, 다음 출구=주황, 이전 출구=녹색, 퀘스트=마젠타)
- 중요 마커(WP, 출구, 포탈) 오버레이

### 화면 가장자리 방향 화살표
- 화면 밖의 출구를 경계에 삼각형 화살표 + 목적지 이름 + 거리(서브타일)로 표시

### 정보 패널 (좌상단)
- 플레이어 이름, 난이도, Area 이름, Area Level (Hell 기준)
- 보스 Area 표시, 진짜 무덤 Area (Act 2 Tal Rasha Tombs)
- 몬스터/오브젝트/방 카운트

### PresetUnit 감지
- Room2 구조체의 PresetUnit을 읽어 **아직 방문하지 않은 방**의 오브젝트도 감지
- 워프포인트, 출구, 퀘스트 오브젝트 등이 던전 어디에 있는지 미리 파악 가능

---

## 3. 기술 스택

| 영역 | 기술 | 용도 |
|------|------|------|
| 언어 | Python 3.11+ | 전체 프로젝트 |
| 메모리 읽기 | pymem | D2R.exe 프로세스 메모리 접근 (ReadProcessMemory 래퍼) |
| 오버레이 GUI | PyQt6 | 투명 오버레이 창 + QPainter 2D 렌더링 |
| Win32 API | ctypes | FindWindowW, GetClientRect, ClientToScreen |
| 로깅 | loguru | 구조화된 로그 |

---

## 4. 디렉토리 구조

```
src/maphack/                     # 맵핵 오버레이 (독립 실행)
├── memory_reader.py             # D2R 프로세스 메모리 리더 (~1,150줄, 핵심 모듈)
├── overlay.py                   # PyQt6 투명 오버레이 렌더러 (~850줄)
├── area_data.py                 # Area ID/이름 매핑, 오브젝트 분류 상수 (~310줄)
├── map_api.py                   # d2mapapi HTTP 클라이언트 (충돌맵, 선택사항)
├── calibrate.py                 # 좌표 캘리브레이션용 디버그 스크린샷 캡처
├── debug_objects.py             # 오브젝트/Room1 구조체 오프셋 조사 도구
└── test_memory.py               # 메모리 리더 연결/읽기 진단 테스트

maphack.bat                      # 간편 실행 배치 파일
requirements.txt                 # Python 의존성
```

---

## 5. 아키텍처 상세

### 5.1 메모리 리더 (`memory_reader.py`)

D2R.exe 프로세스 메모리에서 게임 데이터를 추출하는 핵심 모듈.

#### 프로세스 연결

1. `pymem.Pymem("D2R.exe")`로 프로세스 attach (관리자 권한 필요)
2. `module_from_name`으로 D2R.exe 모듈의 base address + size 획득
3. `VirtualQueryEx`로 읽기 가능한 메모리 영역만 선별하여 전체 스캔

#### 패턴 스캔 (ASLR 대응)

D2R은 실행할 때마다 데이터가 다른 메모리 주소에 로드된다(ASLR). 고정 주소 대신 **바이트 패턴(시그니처)**을 메모리에서 검색하여 핵심 데이터의 주소를 동적으로 찾는다.

| 패턴 이름 | 시그니처 | 찾는 대상 |
|-----------|----------|-----------|
| `hashTable` | `48 03 C7 49 8B 8C C6` | UnitAny 해시 테이블 절대 주소 |
| `ui` | `4C 8D 35 ?? ?? ?? ??` (+ 0/1 배열 검증) | UI 상태 배열 (인벤토리, 맵 등 열림/닫힘) |
| `expansion` | `48 8B 05 ?? ?? ?? ?? 48 8B D9` (+ 포인터 검증) | 확장팩(LoD) 플래그 |

- 와일드카드 마스크: 버전마다 변하는 바이트를 `0x00` 마스크로 무시
- UI 패턴: 후보 주소의 메모리가 0/1로만 구성되어 있는지 추가 검증
- 맵 시드: 패턴 대신 Player → Act → SeedPtr 구조체 체인으로 직접 접근

#### D2R 내부 데이터 구조체

D2RMH (soarqin, MIT License) 프로젝트의 오프셋/구조체 정의를 참고하여 Python으로 포팅했다.

##### UnitAny (0x160 bytes) — 게임 내 모든 "존재"의 공통 구조체

플레이어, 몬스터, 오브젝트, 아이템이 모두 동일한 UnitAny 구조체로 표현된다.

| 오프셋 | 타입 | 필드 | 설명 |
|--------|------|------|------|
| 0x00 | uint32 | UNIT_TYPE | 유닛 종류 (0=Player, 1=Monster, 2=Object, 4=Item) |
| 0x04 | uint32 | UNIT_TXT_FILE_NO | 텍스트 데이터 파일 번호 (몬스터/오브젝트/아이템 종류 ID) |
| 0x08 | uint32 | UNIT_ID | 고유 인스턴스 ID |
| 0x0C | uint32 | UNIT_MODE | 현재 상태 (0=dead, 12=inactive 등) |
| 0x10 | uint64 | UNIT_UNION_PTR | PlayerData/MonsterData/ObjectData 포인터 |
| 0x20 | uint64 | UNIT_ACT_PTR | DrlgAct 포인터 |
| 0x38 | uint64 | UNIT_PATH_PTR | 위치 정보 포인터 (DynamicPath or StaticPath) |
| 0x88 | uint64 | UNIT_STAT_LIST_PTR | StatList 포인터 (레벨, 저항 등) |
| 0x150 | uint64 | UNIT_NEXT_PTR | 다음 유닛 (해시 테이블 링크드 리스트) |

##### HashTable — 유닛 검색 인덱스

128개 버킷의 해시 테이블. 각 버킷이 UnitAny 링크드 리스트의 시작점.

```
HashTable (baseAddr)
  +0x000  [Player bucket 0~127]    각 버킷 → UnitAny → next → next → NULL
  +0x400  [Monster bucket 0~127]
  +0x800  [Object bucket 0~127]
  +0x1000 [Item bucket 0~127]
```

128개 버킷을 순회하면서 각 버킷의 링크드 리스트를 따라가면 현재 로드된 모든 유닛을 수집할 수 있다.

##### 위치 정보 — DynamicPath vs StaticPath

| 유닛 타입 | 위치 구조체 | 좌표 타입 | 주요 오프셋 |
|-----------|-------------|-----------|-------------|
| Player, Monster | DynamicPath | uint16 | POS_X(0x02), POS_Y(0x06) |
| Object, Item | StaticPath | uint32 | POS_X(0x10), POS_Y(0x14) |

좌표 단위는 "서브타일" (타일 1개 = 5 서브타일).

##### Room 구조체 — 던전의 방

D2R의 던전은 사전 정의된 "방(Room)"의 조합으로 랜덤 생성된다.

```
Player → Act → Room1 체인
                  └→ Room2 (맵 레이아웃)
                       ├─ POS_X, POS_Y, SIZE_X, SIZE_Y (타일 좌표)
                       ├─ Level 포인터 → Area ID
                       ├─ PresetUnit 링크드 리스트
                       └─ NearRooms (인접 Room2 배열)
```

- **Room1**: 런타임 방 (플레이어가 방문한 방만 존재)
- **Room2**: 맵 레이아웃 방 (방문 여부와 무관하게 전체 존재)
- **Level**: Area 정보 (Level → Area ID로 현재 지역 파악)

##### PresetUnit — 미방문 방의 오브젝트 감지

HashTable에는 플레이어가 방문한 방의 유닛만 올라온다. 하지만 Room2의 PresetUnit 리스트는 방문 여부와 무관하게 접근 가능하다.

| 오프셋 | 필드 | 설명 |
|--------|------|------|
| 0x04 | txt_file_no | 오브젝트 종류 ID |
| 0x08 | pos_x | 방 내 상대 X 좌표 |
| 0x24 | pos_y | 방 내 상대 Y 좌표 |
| 0x20 | unit_type | 1=monster, 2=object, 5=tile(출구/워프) |
| 0x10 | next | 다음 PresetUnit (링크드 리스트) |

절대 좌표 = Room2.POS * 5 + PresetUnit.pos

type=5(tile)인 PresetUnit은 출구/계단/워프를 의미한다. 인접 Room2의 Level을 비교하여 목적지 Area ID를 결정한다.

##### MonsterData — 몬스터 등급 판별

```python
flag = read_uint8(union_ptr + 0x1A)  # MonsterData.flag
is_champion    = bool(flag & 0x02)
is_unique      = bool(flag & 0x04)   # 랜덤 보스 (Enchanted)
is_super_unique = bool(flag & 0x08)  # 고정 슈퍼유니크 (Pindleskin 등)
```

퀘스트 보스는 txtFileNo 기반 (Andariel=156, Duriel=211, Mephisto=242, Diablo=243, Baal=544/570) + 보스 Area에서의 슈퍼유니크 플래그 조합으로 판별.

##### StatList — 스탯 읽기

유니크 이상 몬스터의 레벨과 면역 속성을 읽는다.

| Stat ID | 의미 | 면역 기준 |
|---------|------|-----------|
| 12 | Level | - |
| 39 | Fire Resist | >= 100 → Fire Immune |
| 41 | Lightning Resist | >= 100 → Lightning Immune |
| 43 | Cold Resist | >= 100 → Cold Immune |
| 45 | Poison Resist | >= 100 → Poison Immune |
| 36 | Physical Resist | >= 100 → Physical Immune |
| 37 | Magic Resist | >= 100 → Magic Immune |
| 194 | Num Sockets | 아이템 소켓 수 |

StatList는 base(0x30/0x38) + full(0x88/0x90) 두 세트의 Stat 배열을 갖는다. 각 Stat 엔트리는 8바이트 (layer:u16, id:u16, value:i32).

#### 수집 데이터 요약

| 카테고리 | 수집 항목 |
|----------|-----------|
| 플레이어 | 이름, 좌표(x,y), Act, Area ID, 난이도, 맵 시드, 진짜 무덤 Area ID |
| 몬스터 | 좌표, txtFileNo, 등급(일반/챔피언/유니크/슈퍼유니크/보스), 레벨, 면역 속성, 인챈트 |
| 오브젝트 | 좌표, txtFileNo, 카테고리(워프포인트/포탈/슈라인/상자/출구/퀘스트) |
| 아이템(바닥) | 좌표, txtFileNo, 품질(1~8), 소켓 수, 참/룬/주요 베이스 판별 |
| 방 구조 | 타일 좌표, 크기, Area ID (전체 던전 레이아웃) |
| PresetUnit | 좌표, 타입, txtFileNo, 목적지 Area ID (미방문 방 포함) |
| UI 상태 | 인벤토리/캐릭터/스킬트리/맵/ESC메뉴/웨이포인트/퀘스트/파티 열림 여부 |

#### 업데이트 사이클 (50ms마다)

```
update()
 ├─ _read_player_unit()       # Player HashTable → 활성 플레이어 유닛 (act_ptr 있는 것)
 │   └─ path → 좌표, room → area_id, act → difficulty, misc → real_tomb
 ├─ read_map_seed()           # Act → SeedPtr → 맵 시드
 ├─ read_ui_state()           # UI 배열 읽기
 ├─ _read_rooms()             # Act → Room1 체인 → Level 수집 → Room2 전체 체인
 │   └─ _read_preset_units()  # 각 Room2의 PresetUnit 리스트
 │   └─ _resolve_exit_destinations()  # 미결 출구에 공간 기반 fallback
 ├─ Monster HashTable 순회    # _on_monster_unit (dead/mercenary 필터, 등급/스탯 읽기)
 ├─ Object HashTable 순회     # _on_object_unit (StaticPath 좌표)
 └─ Item HashTable 순회       # _on_item_unit (바닥 아이템만, 소켓/참/룬 필터)
```

---

### 5.2 오버레이 렌더러 (`overlay.py`)

#### 투명 오버레이 창 원리

```python
self.setWindowFlags(
    Qt.WindowType.FramelessWindowHint         # 타이틀바/테두리 없음
    | Qt.WindowType.WindowStaysOnTopHint      # 항상 최상위
    | Qt.WindowType.Tool                      # 작업표시줄에 안 뜸
    | Qt.WindowType.WindowTransparentForInput  # 마우스 클릭이 게임으로 통과
)
self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)   # 배경 투명
self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)   # 포커스 뺏지 않음
```

- `WindowTransparentForInput`이 핵심 — 이 플래그가 없으면 오버레이가 클릭을 가로채서 게임 조작 불가
- 3초마다 `FindWindowW("Diablo II: Resurrected")`로 D2R 창 위치/크기를 재탐색하여 오버레이 위치 동기화
- D2R 창이 없으면 오버레이를 숨기고 데이터 초기화

#### 이소메트릭 좌표 변환

D2R은 2D 이소메트릭 뷰. 게임 좌표(gx, gy)를 화면 픽셀 좌표(sx, sy)로 변환:

```
dx = gx - player_x
dy = gy - player_y

screen_x = screen_width/2  + (dx - dy) * scale_x
screen_y = screen_height/2 + (dx + dy) * scale_y + offset_y

scale_y = scale_x / 2    (이소메트릭 2:1 비율)
```

- `(dx - dy)` = 화면 가로 방향 이동량 (이소메트릭 x축: 오른쪽 아래)
- `(dx + dy)` = 화면 세로 방향 이동량 (이소메트릭 y축: 왼쪽 아래)
- 1080p 기준 `scale_x = 3.3`, `offset_y = -10` (캘리브레이션 값)

#### 렌더링 레이어 순서

`paintEvent`에서 QPainter로 아래→위 순서로 그린다:

1. **방 구조** — Room의 4꼭지점을 이소메트릭 변환하여 반투명 다각형으로 표시
2. **PresetUnit** — 원거리/미방문 방의 출구(다이아몬드), 워프포인트, 포탈, 슈라인, 상자
3. **오브젝트** — HashTable에서 읽은 가까운 오브젝트 (카테고리별 도형)
4. **바닥 아이템** — 참/룬/베이스 아이템 (품질별 색상 배경박스 + 이름 텍스트)
5. **몬스터** — 등급별 차등 마커 (아래 표 참조)
6. **플레이어** — 화면 중앙 녹색 십자(+)
7. **화면 가장자리 화살표** — 화면 밖 출구의 방향 삼각형 + 거리
8. **미니맵** — 좌하단, 전체 던전 축소 뷰

#### 몬스터 등급별 마커

| 등급 | 도형 | 색상 | 크기 | 추가 효과 |
|------|------|------|------|-----------|
| 일반 | 원 | 빨간색 `(255,60,60)` | r=4 | - |
| 챔피언 | 다이아몬드 | 파란색 `(100,150,255)` | s=6 | - |
| 유니크 (랜덤보스) | 삼각형 | 주황색 `(255,170,0)` | s=8 | RadialGradient 글로우 + 레벨/면역 텍스트 |
| 슈퍼유니크 | 4꼭지 별 | 금색 `(255,215,0)` | s=10 | RadialGradient 글로우 + 레벨/면역 텍스트 |
| 퀘스트 보스 | 4꼭지 별 | 빨간색 `(255,0,0)` | s=12 | 강한 RadialGradient 글로우 + 레벨/면역 텍스트 |

면역 표시 형식: `L87 F/C` = 87레벨, Fire/Cold 면역

#### 아이템 품질별 색상

| 품질 코드 | 이름 | 색상 |
|-----------|------|------|
| 1 | Inferior | 회색 |
| 2 | Normal | 흰색 |
| 3 | Superior | 흰색 |
| 4 | Magic | 파란색 |
| 5 | Set | 녹색 |
| 6 | Rare | 노란색 |
| 7 | Unique | 금색 |
| 8 | Crafted | 주황색 |

참(Charm)=녹색, 룬(Rune)=주황색, 주요 베이스 아이템=연보라색으로 별도 표시.

#### 출구 방향 색상

| 조건 | 색상 | 의미 |
|------|------|------|
| 목적지 Area ID < 현재 | 녹색 `(100,255,100)` | 이전 구역 (위로) |
| 목적지 Area ID > 현재 | 주황색 `(255,140,40)` | 다음 구역 (아래로) |
| 목적지가 마을 | 녹색 | 마을 방향 |

#### 미니맵 방 색상 코딩

| 내용물 | 테두리 색상 | 채우기 색상 |
|--------|-------------|-------------|
| 퀘스트 오브젝트 | 마젠타 | 짙은 마젠타 |
| 출구 (다음) | 주황 | 짙은 주황 |
| 출구 (이전) | 녹색 | 짙은 녹색 |
| 워프포인트 | 하늘색 | 짙은 하늘색 |
| 포탈 | 보라 | 짙은 보라 |
| 상자 | 금색 | 짙은 금색 |
| 슈라인 | 연녹색 | 짙은 연녹색 |
| 일반 방 | 어두운 녹색 | 거의 투명 |

우선순위: 퀘스트 > 출구 > 워프포인트 > 포탈 > 상자 > 슈라인

---

### 5.3 오브젝트 분류 (`area_data.py`)

모든 오브젝트는 `txtFileNo`로 종류를 판별한다. D2R 오픈소스 맵뷰어(d2r-mapview, D2RMH)에서 검증된 ID를 하드코딩 Set으로 관리.

```python
def classify_object(txt_file_no: int) -> str:
    if txt_file_no in QUEST_IDS:    return "quest"
    if txt_file_no in WAYPOINT_IDS: return "waypoint"
    if txt_file_no in PORTAL_IDS:   return "portal"
    if txt_file_no in SHRINE_IDS:   return "shrine"
    if txt_file_no in CHEST_IDS:    return "chest"
    return "other"
```

주요 ID:
- **워프포인트**: 119, 145, 237, 324, 398, 402, 429, 494, 496, 511, 539 (Act별 다름)
- **포탈**: 59(TP), 60(Red Portal), 357(호라존 일지), 376(메피스토 다리), 582(아케인 텔레패드)
- **퀘스트**: 17(케언 스톤), 152(오리피스), 269(서머너 플랫폼), 357(일지)
- **보스 몬스터**: 156(안다리엘), 211(듀리엘), 242(메피스토), 243(디아블로), 544/570(바알)

기타 데이터:
- 136개 Area ID → 이름 매핑 (Act 1~5 + Uber 지역)
- Hell 난이도 Area Level (alvl) 테이블
- 주요 베이스 아이템 txtFileNo (Thresher, Monarch, Archon Plate 등 20종)
- 룬 이름 테이블 (El~Zod, txtFileNo 620~652)
- 참 ID (Small/Large/Grand Charm: 613/614/615)

---

### 5.4 맵 API 클라이언트 (`map_api.py`, 선택사항)

외부 `d2mapapi_httpd` 서버와 연동하여 충돌맵(CollisionMap) 데이터를 가져온다.

- **사전 요구**: 레거시 Diablo II (v1.11~1.13d) 설치 + d2mapapi_httpd.exe 빌드/다운로드
- **요청**: `GET http://localhost:8000/{seed}/{difficulty}/{areaId}`
- **응답**: offset, size, crop, mapData(RLE), exits, npcs, objects
- **RLE 디코딩**: mapData를 2D walkable 그리드로 변환 (non-walkable ↔ walkable 교대, -1=행 끝)
- 캐시 지원 (seed+difficulty+areaId 키)

> 맵핵 오버레이의 핵심 기능(몬스터/오브젝트/출구 표시)은 메모리 리더만으로 동작한다. map_api는 충돌맵 기반 경로 탐색 등 확장 기능을 위한 것이다.

---

## 6. 실행 방법

### 사전 요구

- Windows 10/11 64bit
- Python 3.11+
- D2R 실행 중 (1920x1080 해상도)
- **관리자 권한** (D2R.exe 프로세스 메모리 읽기에 필요)

### 설치

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

핵심 의존성: `pymem`, `PyQt6`, `loguru`

### 실행

```bash
# 관리자 권한 터미널에서:
python src/maphack/overlay.py

# 또는 배치 파일:
maphack.bat
```

### 진단 테스트

```bash
# 연결/패턴스캔/데이터읽기 진단:
python src/maphack/test_memory.py
```

출력 항목: 관리자 권한 확인, pymem 설치 확인, 패턴 스캔 결과, 플레이어 데이터, UI 상태, 유닛 카운트, 15초 실시간 좌표 모니터링

---

## 7. 외부 참조

| 프로젝트 | 라이선스 | 참고 내용 |
|----------|----------|-----------|
| **D2RMH** (soarqin) | MIT | 메모리 구조체 오프셋, UnitAny/Room/StatList 정의 |
| **d2r-mapview** | - | txtFileNo 매핑, 아이템/오브젝트 ID 검증 |
| **d2mapapi** | - | 충돌맵 HTTP API 프로토콜 |
