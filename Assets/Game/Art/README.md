# 아트 교체 안내

이 폴더의 프리팹과 텍스처는 **임시 외형**입니다. 직접 만든 모델이나 구매한 에셋으로 바꿔도 퍼즐은 그대로 동작합니다.

## 교체 방법

1. `Props/<id>.prefab` 파일을 새 모델로 바꿉니다. 프리팹을 열어 내용을 바꿔도 되고, 같은 이름의 새 프리팹으로 덮어써도 됩니다.
2. 아래 표의 **움직이는 부위 이름**을 새 모델의 자식 오브젝트 이름에 그대로 붙입니다.
3. 방을 다시 생성합니다: `tools/unity.sh run Workshop.EditorTools.RoomBuilder.Build`
   - 생성기는 이미 있는 프리팹을 **절대 덮어쓰지 않습니다**.
   - 클릭 영역은 새 모델의 크기에 맞춰 자동으로 다시 계산됩니다.
   - 모델에 콜라이더가 없으면 외곽 크기에 맞는 상자 콜라이더가 자동으로 붙습니다.

## 기준 좌표

- 각 프리팹의 원점은 **벽 앞 바닥 위**입니다. 벽에 거는 물건(그림, 창문, 벽등)은 원점이 걸리는 높이에 있습니다.
- **+X**는 플레이어가 벽을 바라볼 때의 오른쪽, **+Y**는 위쪽입니다.
- **-Z**는 벽에서 방 안쪽(플레이어 쪽)으로 향하는 방향입니다.
- 크기는 미터 단위입니다. 임시 외형과 크기가 크게 다르면 카메라 구도에서 잘릴 수 있습니다.

## 움직이는 부위 이름

| 프리팹 | 부위 이름 | 하는 일 |
|---|---|---|
| `door` | `Door` | 탈출할 때 열리는 문짝입니다. 피벗은 경첩 쪽(왼쪽)에 둡니다. |
| `wall_clock` | `HourHand`, `MinuteHand` | 시계 바늘입니다. 피벗은 문자판 중심에 두고, 12시 방향(+Y)을 가리키게 둡니다. |
| `wall_clock` | `PendulumDoor` | 시계를 맞추면 열리는 진자 문입니다. 피벗은 왼쪽 경첩에 둡니다. |
| `bookshelf` | `Book_sun`, `Book_wave`, `Book_tree`, `Book_moon` | 단서 책 4권입니다. 누르면 안쪽(+Z)으로 3cm 들어갑니다. |
| `bookshelf` | `Panel` | 책 퍼즐을 풀면 안쪽으로 30cm 밀려 들어가는 비밀칸 판자입니다. |
| `workbench` | `Drawer` | 작은 열쇠로 여는 서랍입니다. 앞쪽(-Z)으로 32cm 나옵니다. 위가 뚫린 상자 형태여야 합니다. |
| `music_box` | `Lamp0` ~ `Lamp3` | ★ ● ▲ ■ 순서의 기호입니다(왼쪽부터). 부위 안에서 `symbol_*` 머티리얼을 쓰는 렌더러 하나가 빛나므로, 그 머티리얼의 Emission이 켜져 있어야 합니다. |
| `music_box` | `Crank` | 손잡이를 꽂았을 때 보이는 모습입니다. |
| `painting` | `Canvas`, `Lens` | `Canvas`는 돋보기를 쓰는 대상입니다. `Lens`는 '10:15'가 확대되어 보이는 원판입니다. |
| `safe` | `Door`, `Dial0` ~ `Dial3`, `Handle` | 다이얼은 로컬 X축으로 90°씩 돌아갑니다. 면 k(0~3)에는 ★ ● ▲ ■ 중 k번째 기호가 정면에 오도록 붙입니다. |

## 퍼즐 단서. 지우면 안 됩니다

- **책등 문양:** 해(빨강), 물결(파랑), 나무(초록), 달(검정)
- **풍경화:** 오른쪽 아래 구석의 아주 작은 글씨 '10:15'(`Textures/painting.png`)
- **오르골 뚜껑과 금고 다이얼:** ★ ● ▲ ■ 기호
- **벽시계 시작 시각:** 7시 40분

## Blender로 다시 만들기

Blender로 만든 소품은 `tools/blender/props/<id>.py` 스크립트 하나에서 나옵니다. 모델을 고친 뒤에는 아래 순서로 다시 만듭니다.

```
tools/blender/run.sh <id> build check export render
tools/unity.sh run Workshop.EditorTools.PropModels.Build
tools/unity.sh run Workshop.EditorTools.RoomBuilder.Build
```

1. `run.sh`는 화면 없는 Blender에서 모델을 만들고, 자기 검사(`check`)를 통과할 때만 `Models/<id>.fbx`로 내보냅니다. 미리보기는 `tools/blender/out/<id>/`에 저장됩니다.
2. `PropModels.Build`는 재질표대로 `Materials`를 맞춘 뒤 모델마다 `Props/<id>.prefab`(벽과 바닥은 `Room/room_shell.prefab`, 쪽지는 `note.fbx` 하나로 `note1`~`note4`)을 다시 만듭니다. 모델의 `COL_` 상자는 BoxCollider가 되고, 이 프리팹에는 `placeholder` 라벨이 붙지 않습니다.
3. `RoomBuilder.Build`로 방을 다시 생성합니다.
4. 확인은 `tools/unity.sh run Workshop.EditorTools.ViewCapture.CaptureAll`로 합니다(`WORKSHOP_CAPTURE_SIZE`, `WORKSHOP_CAPTURE_DIR`). 시점마다 PNG 하나와, 크랭크를 꽂고 첫 기호에 불이 들어온 오르골 연주 장면 `zoom_desk_tune.png`, 금고 다이얼을 정답(▲ ● ■ ★)으로 돌린 `zoom_safe_code.png`를 저장합니다. 퍼즐이 풀려 열린 모습도 함께 저장합니다. `zoom_shelf_open`, `zoom_desk_open`, `zoom_clock_open`, `zoom_safe_open`은 각 근접 시점에서 그 퍼즐의 플래그만 켠 장면(열린 부위와 드러난 물건), `zoom_painting_open`은 돋보기 렌즈에 '10:15'가 드러난 그림이고, `wall_n_door_open`은 엔딩처럼 문이 열린 북쪽 벽입니다.

깨끗한 체크아웃에서 소품 전부를 다시 만들 때는 `tools/blender/build_all.sh`를 씁니다. `props/`의 스크립트마다(`_`로 시작하는 것은 빼고) `run.sh <id> build check export`를 화면 없는 Blender 세 개까지 동시에 돌려 `Models/`로 내보내고, 각 Blender의 출력은 `tools/blender/out/<id>/build.log`에 남깁니다. 한 소품이라도 자기 검사에 걸리면 그 소품은 내보내지 않고, 새 소품을 더 시작하지 않으며, 돌던 것만 마친 뒤 실패한 이름을 찍고 1로 끝납니다. `build_all.sh <id> ...`처럼 일부만 고를 수 있고, `KIT_EXPORT_DIR=<폴더>`를 주면 `Models/` 대신 그 폴더에 씁니다(커밋된 FBX와 비교할 때). FBX는 만든 시각과 내부 ID가 매번 달라 바이트로는 같지 않으니, 비교는 내용(물체, 위치, 면, UV, 재질)으로 합니다. 그 뒤는 위의 2~4단계와 같습니다.

크기, 부위 피벗, 다른 소품이 올라가는 자리는 `tools/blender/spec/props.json`에, 재질 이름은 `tools/blender/kit/materials.json`에 있습니다. `maps`가 켜진 재질의 텍스처(`Textures/kit/<이름>_albedo.png`, `_normal.png`)는 `Blender -b --factory-startup --python tools/blender/kit/bake.py -- <이름>`으로 다시 굽습니다. 쪽지의 글씨(`note`), 병뚜껑 라벨(`jar_label`), 방의 때와 그을음·기름 얼룩 데칼(`aging`, 영역은 `kit.AGING`), 열린 문간의 새벽빛(`dawn_doorway`, 문턱에서 가장 밝고 위로 갈수록 옅어지는 발광 맵 `Textures/kit/dawn_doorway.png`)도 여기서 나옵니다. 스타일과 공용 모듈(`tools/blender/kit`) 사용법은 `tools/blender/props/music_box.py`를 기준으로 합니다. Unity 배치 실행은 에디터가 닫혀 있을 때만 합니다.

## 임시 외형 다시 만들기

임시 외형을 수정한 뒤 다시 만들 때만 아래 명령을 씁니다.

```
WORKSHOP_REBUILD_ART=1 tools/unity.sh run Workshop.EditorTools.RoomBuilder.Build
```

`placeholder` 라벨이 붙은 프리팹과 이 폴더의 머티리얼만 다시 만듭니다. 라벨이 없는 프리팹(직접 교체한 것)은 건드리지 않습니다.

텍스처는 `python3 tools/gen_textures.py Assets/Game/Art/Textures`로 다시 그립니다.
