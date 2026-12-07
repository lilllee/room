# 시계공의 작업실 (The Clockmaker's Workshop)

Steam 출시를 목표로 만드는 1인칭 고정 시점 방탈출 퍼즐 게임입니다.
플레이어는 연락이 끊긴 시계공 할아버지의 작업실에서 깨어나고, 문은 잠겨 있습니다.
조용하고 약간 으스스한 미스터리이며, 점프 스케어는 없습니다.

- 버전: 0.1.0 (첫 번째 방 「작업실」)
- 엔진: Unity 6000.6.12f1, URP 17.6
- 언어: 한국어, 영어 (`Assets/Game/Localization/Source/strings.tsv`)
- 대상 플랫폼: Windows (macOS 빌드는 지금은 만들지 않습니다)

## 진행 상황

| 항목 | 상태 |
|---|---|
| 첫 번째 방 퍼즐, 힌트, 저장, 엔딩 | 완료 |
| 소품 22개와 방 전체를 Blender 모델로 교체 | 완료, 리뷰 통과 |
| 효과음 15개를 soundbox로 제작해 교체 | 완료 |
| 방 전체 마감 작업 (유리, 황동, 세월감, 쪽지 글씨) | 완료, 리뷰 대기 |
| 아이콘과 타이틀 이미지 재생성, Windows 빌드 | 남음 |
| 브랜치 전체 최종 리뷰 | 남음 |
| 플레이어 빌드를 사람이 직접 끝까지 플레이 | 남음 (Windows에서) |

작업 기록은 `docs/superpowers/`에 있습니다.
- 설계 문서: `specs/2026-12-06-puzzle-escape-design.md` (게임), `specs/2026-12-07-room01-art-sound-design.md` (아트와 사운드 교체)
- 구현 계획: `plans/` 아래 같은 날짜의 파일

## 조작

- **벽면 이동:** 좌우 화살표로 북, 동, 남, 서 벽면을 오갑니다.
- **확대:** 물건을 클릭하면 근접 시점으로 바뀌고, 아래 화살표로 돌아갑니다.
- **아이템 사용:** 인벤토리에서 아이템을 고른 채 물건을 클릭합니다. 더블클릭하면 크게 봅니다.
- **힌트:** 오른쪽 위 [? 힌트]. 퍼즐마다 3단계로 나오며, 사용 횟수는 엔딩에 표시됩니다.

## 필요한 것

| 도구 | 용도 |
|---|---|
| Unity 6000.6.12f1 | 게임 실행, 테스트, 빌드 |
| Blender 5.3 (`/Applications/Blender.app`) | 소품 모델 다시 만들기 (아트를 바꿀 때만) |
| Python 3 + `tools/.venv` (`tools/requirements.txt`) | 효과음 후보 만들기, 텍스처 생성 |
| soundbox (`~/Documents/project/tools/soundbox` 또는 `$SOUNDBOX_DIR`) | 효과음 후보 만들기 (사운드를 바꿀 때만) |

## 자주 쓰는 명령

아래 명령은 Unity를 배치 모드로 실행합니다. **Unity 에디터가 열려 있으면 실행하지 마세요.**
같은 프로젝트를 두 Unity가 동시에 열 수 없습니다.

```bash
tools/unity.sh test EditMode            # 에디트 모드 테스트
tools/unity.sh test PlayMode            # 플레이 모드 테스트 (전체 플레이스루 포함)
tools/unity.sh run Workshop.EditorTools.Pipeline.BuildAll   # 원본에서 파생되는 것을 전부 다시 생성
tools/unity.sh build win                # Windows 빌드 후 tools/smoke_player.sh로 점검
```

`Pipeline.BuildAll`은 다음을 차례로 다시 만듭니다: 텍스트 표, 게임 내용, 렌더링 설정, 오디오, 장면(`Room01.unity`), 아이콘, 타이틀 이미지.
빌드 결과는 `Builds/` 아래에 생기며 git에 올리지 않습니다.
빌드 점검(`smoke_player.sh`)은 생략하지 마세요. 다른 플랫폼용 Addressables가 들어가 글자가 하나도 안 나오는 빌드가 한 번 나온 적이 있습니다.

### 화면 캡처

모든 시점을 이미지로 저장합니다. 화면 비율별로 확인할 때 씁니다.

```bash
WORKSHOP_CAPTURE_SIZE=1920x1080 WORKSHOP_CAPTURE_DIR=Logs/captures/check/1920x1080 \
  tools/unity.sh run Workshop.EditorTools.ViewCapture.CaptureAll
```

벽면 4개, 근접 시점, 각 수납공간을 연 상태(`zoom_*_open`), 엔딩의 문이 열린 상태(`wall_n_door_open`)가 저장됩니다.
확인하는 화면 크기는 1920x1080, 1920x1200, 2560x1080 세 가지입니다.

## 폴더 구조

```
Assets/Game/
  Art/          모델(FBX), 프리팹, 재질, 텍스처, 아이콘, 타이틀 — 사용법은 Art/README.md
  Audio/        효과음과 배경음, 출처는 Audio/CREDITS.md
  Content/      퍼즐과 아이템 데이터
  Localization/ 한국어·영어 문장 (Source/strings.tsv가 원본)
  Scenes/       Room01.unity (RoomBuilder가 생성)
  Scripts/      게임 코드, Editor/ 아래는 생성 도구
  Tests/        EditMode, PlayMode 테스트
tools/
  unity.sh            Unity 배치 실행
  smoke_player.sh     빌드 점검
  blender/            Blender 툴킷(kit), 소품 스크립트(props), 소품 규격(spec/props.json)
  sfx/                효과음 만들기(foley.py, soundbox_pass.py)
docs/superpowers/     설계 문서와 구현 계획
```

## 아트

모든 소품과 방은 `tools/blender/props/<id>.py` 스크립트로 Blender에서 만듭니다.
손으로 수정한 모델은 없으므로, 스크립트만 있으면 언제든 같은 결과를 다시 만들 수 있습니다.

```bash
tools/blender/run.sh safe build check export render    # 금고를 만들고, 규격 검사, FBX 내보내기, 미리보기 렌더
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python tools/blender/tests/run_tests.py   # 툴킷 테스트
```

- 재질은 `tools/blender/kit/materials.json` 한 곳에서 정의하고, Blender와 Unity가 같은 표를 씁니다.
- 규격 검사(`check`)는 크기, 바닥 높이, 삼각형 수, 움직이는 부위의 회전 중심, 클릭용 충돌 상자를 확인합니다.
- 모델을 Unity에 넣는 순서, 퍼즐 단서라서 바꾸면 안 되는 부분은 [`Assets/Game/Art/README.md`](Assets/Game/Art/README.md)에 있습니다.

## 사운드

효과음 후보는 soundbox의 두 로컬 모델(Stable Audio 3.0 SFX, MiDashengLM-Gen)로 만들고, 사람이 들어 보고 골랐습니다.

```bash
tools/.venv/bin/python tools/sfx/soundbox_pass.py all    # 후보 생성 → 걸러내기 → 마스터링 → 비교용 릴
```

결과는 `tools/sfx/out/`에만 쓰이고, 게임 파일은 사람이 고른 뒤에만 바뀝니다. 각 소리의 출처와 라이선스는 [`Assets/Game/Audio/CREDITS.md`](Assets/Game/Audio/CREDITS.md)에 있습니다.

## 출시 전에 직접 해야 하는 일

- [ ] **Stability AI 커뮤니티 라이선스 등록:** https://stability.ai/community-license
  Stable Audio로 만든 효과음을 상업적으로 쓰려면 필요합니다 (연 매출 100만 달러 미만 무료).
- [ ] **Gemma 이용 약관 동의:** https://ai.google.dev/gemma/terms
  Stable Audio 3.0 SFX에 Gemma 구성 요소가 들어 있습니다.
- [ ] **Windows에서 플레이어 빌드를 처음부터 끝까지 직접 플레이**
  아직 사람이 빌드를 끝까지 플레이한 적이 없습니다.
- [ ] Windows 성능 확인: 추가 조명 그림자 아틀라스가 4096입니다. 느리면 그림자 조명 수를 줄이고 2048로 낮춥니다.
