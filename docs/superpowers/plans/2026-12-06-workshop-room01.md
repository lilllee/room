# 「시계공의 작업실」 방 1 수직 슬라이스 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 타이틀에서 시작해 방 1의 퍼즐 6개와 출입문을 풀고 엔딩까지 가는, Steam 출시 품질 기준의 수직 슬라이스를 만든다. macOS와 Windows 빌드를 모두 낸다.

**Architecture:** 판정, 상태, 저장 로직은 `Workshop.Core`의 순수 C# 클래스로 만들고 EditMode 테스트로 검증한다. 씬 오브젝트와 연출은 `Workshop.Runtime`의 MonoBehaviour가 Core를 호출하는 구조다. 씬, 에셋, 설정은 전부 `Workshop.EditorTools`의 에디터 스크립트가 배치 모드로 생성한다. 손으로 편집한 씬은 없다. UI는 UI Toolkit(UXML/USS 텍스트 파일)로 만든다.

**Tech Stack:** Unity 6000.6.12f1, URP, Input System, UI Toolkit, Unity Localization, Unity Test Framework, Python 3 표준 라이브러리(효과음 합성)

**Spec:** `docs/superpowers/specs/2026-12-06-puzzle-escape-design.md`

## Global Constraints

- Unity 실행 파일: `/Applications/Unity/Hub/Editor/6000.6.12f1/Unity.app/Contents/MacOS/Unity`. 프로젝트 루트는 `/Users/ijunho/Documents/project/game`(Assets/, Packages/, ProjectSettings/, docs/, tools/가 같은 레벨).
- 씬과 에셋은 에디터 스크립트로만 만든다. `.unity`, `.asset`, `.prefab`을 손으로 편집하지 않는다. 생성 스크립트를 고치고 다시 실행한다. **예외:** `Assets/Game/Art/` 아래의 외형 프리팹은 사용자가 언제든 교체할 수 있는 영역이다. 생성 스크립트는 이 프리팹이 없을 때만 임시 외형을 만들고, 이미 있으면 절대 덮어쓰지 않는다.
- 기준 해상도 1920×1080. 16:10과 21:9에서도 UI가 깨지거나 클릭 영역이 어긋나지 않는다.
- 조작은 마우스만 쓴다.
- 플레이어에게 보이는 문자열은 전부 Localization 테이블에서 가져온다. 코드에 한국어 리터럴을 쓰지 않는다.
- 문구는 Task 5의 표를 정본으로 한다. 상투적이거나 과장된 문장을 쓰지 않고, 같은 설명 문장을 재사용하지 않는다.
- 모든 클릭에 시각과 청각 반응이 있다. 기본 Unity 버튼이나 기본 스킨을 노출하지 않는다.
- 쓰지 않는 코드, 예비 확장 지점, 한 번만 쓰는 래퍼 계층을 만들지 않는다.
- 유료 에셋을 쓰지 않는다. 폰트는 Noto Sans KR(OFL)이고 라이선스 파일을 함께 커밋한다.
- 커밋 메시지 끝에 다음 줄을 붙인다: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`

## Review Focus

1. **진행 중에 종료한 뒤 이어하기:** 서랍을 열거나 손잡이를 끼운 상태가 오브젝트 상태, 인벤토리, 힌트 단계까지 그대로 복원돼야 한다. → Task 7, Task 13
2. **카메라 전환 중이나 연타로 클릭:** 같은 동작이 두 번 실행되거나 전환이 꼬이면 안 된다. 전환 중에는 입력을 잠근다. → Task 8
3. **아이템을 선택한 채 엉뚱한 대상을 클릭:** "여기엔 쓸 수 없다"는 반응이 나오고 선택은 해제된다. 아이템은 사라지지 않는다. → Task 7
4. **저장 파일이나 설정 파일이 깨졌거나 없음:** 크래시 없이 새 게임과 기본 설정으로 시작한다. 깨진 파일은 `.bak`으로 보존한다. → Task 4
5. **UI 위를 클릭:** 인벤토리 바나 패널 위를 클릭했을 때 그 뒤의 3D 오브젝트가 반응하면 안 된다. → Task 10

---

## 파일 구조

```
Assets/Game/
  Scripts/Core/            Workshop.Core.asmdef      GameState, Inventory, *Logic, HintProgress, JsonFile, SaveSerializer, SettingsData
  Scripts/Runtime/         Workshop.Runtime.asmdef   GameSession, Interaction/, Puzzles/, View/, UI/, Audio/, Settings/, Content/(SO 정의)
  Scripts/Editor/          Workshop.EditorTools.asmdef  Bootstrap, LocalizationImporter, ContentBuilder, RoomBuilder, TitleBuilder, ViewCapture, BuildScript
  Tests/EditMode/          Workshop.Tests.EditMode.asmdef
  Tests/PlayMode/          Workshop.Tests.PlayMode.asmdef
  UI/                      *.uxml, Theme.uss, PanelSettings.asset(생성)
  Localization/Source/strings.tsv   (key \t ko \t en) - 문구의 정본
  Fonts/                   NotoSansKR-*.ttf, OFL.txt
  Audio/                   *.wav (tools/gen_audio.py로 생성), Main.mixer(생성)
  Content/                 ItemDef/PuzzleDef/RoomDef .asset (생성)
  Scenes/                  Title.unity, Room01.unity (생성)
tools/
  unity.sh                 배치 모드 래퍼 (test/run/build)
  gen_audio.py             효과음과 음악 합성
```

---

### Task 1: 프로젝트 부트스트랩과 툴체인

**Files:**
- Create: `.gitignore`(Unity 표준과 `Logs/`, `Builds/`), `tools/unity.sh`, `Assets/Game/Scripts/Editor/Bootstrap.cs`, 5개 asmdef, `Assets/Game/Tests/EditMode/SmokeTest.cs`

**Interfaces:**
- Produces: `tools/unity.sh test <EditMode|PlayMode>`(결과 요약을 출력하고 실패 시 종료 코드 1), `tools/unity.sh run <Class.Method>`(`-batchmode -quit -executeMethod`), `Workshop.EditorTools.Bootstrap.InstallPackages()`

- [ ] **Step 1:** `git init`, `.gitignore` 작성, `docs/`를 첫 커밋으로 올린다.
- [ ] **Step 2:** Windows 빌드 모듈을 설치한다. `"/Applications/Unity Hub.app/Contents/MacOS/Unity Hub" -- --headless install-modules --version 6000.6.12f1 -m windows-mono`. 성공 기준: `ls /Applications/Unity/Hub/Editor/6000.6.12f1/PlaybackEngines`에 `WindowsStandaloneSupport`가 보인다. 실패하면 사용자에게 Hub에서 "Windows Build Support (Mono)"를 추가해 달라고 요청하고, Task 14 전까지만 해결되면 된다.
- [ ] **Step 3:** `Unity -batchmode -quit -createProject /Users/ijunho/Documents/project/game -logFile Logs/create.log`로 프로젝트를 만든다. 성공 기준: `ProjectSettings/ProjectVersion.txt`에 `6000.6.12f1`이 있다.
- [ ] **Step 4:** `Bootstrap.InstallPackages()`를 작성한다. `PackageManager.Client.AddAndRemove`로 `com.unity.render-pipelines.universal`, `com.unity.inputsystem`, `com.unity.localization`, `com.unity.test-framework`를 추가하고 요청이 끝날 때까지 대기한다. 이어서 PlayerSettings의 Active Input Handling을 Input System 전용으로, 회사명을 `KnowWhereSoft`로, 제품명을 `The Clockmaker's Workshop`으로 설정한다. 실행: `tools/unity.sh run Workshop.EditorTools.Bootstrap.InstallPackages`
- [ ] **Step 5:** asmdef 5개를 만든다. Core는 엔진 참조를 허용하되 Runtime을 참조하지 않는다. Runtime은 Core, InputSystem, Localization, URP를 참조한다. Editor는 Editor 플랫폼 전용이다. 테스트 두 개는 `UNITY_INCLUDE_TESTS`를 조건으로 한다. 여기에 `SmokeTest.Passes()`를 추가한다.
- [ ] **Step 6:** `tools/unity.sh test EditMode`를 실행한다. 기대 결과: `Passed: 1 Failed: 0`
- [ ] **Step 7:** 커밋한다. `chore: bootstrap Unity 6 project, packages, test tooling`

### Task 2: GameState와 Inventory

**Files:** Create `Scripts/Core/GameState.cs`, `Scripts/Core/Inventory.cs`. Test `Tests/EditMode/GameStateTests.cs`, `InventoryTests.cs`

**Interfaces:**
- Produces:
  - `Inventory`: `const int Capacity = 8`, `IReadOnlyList<string> Items`, `string Selected`(null 가능), `bool Add(string id)`(가득 찼거나 이미 있으면 false), `bool Remove(string id)`(선택된 아이템이면 선택 해제), `bool Contains(string id)`, `void Select(string id)`(같은 아이템을 다시 선택하면 해제, null이면 해제), `event Action Changed`
  - `GameState`: `Inventory Inventory`, `bool HasFlag(string)`, `bool SetFlag(string)`(새로 설정됐을 때만 true를 반환하고 `FlagSet` 이벤트 발행), `IReadOnlyCollection<string> Flags`, `event Action<string> FlagSet`, `int HintLevel(string puzzleId)`(0..3), `int RevealHint(string puzzleId)`(최대 3까지 증가시키고 새 레벨을 반환), `int TotalHintsUsed`, `event Action Changed`(플래그, 인벤토리, 힌트 중 무엇이 바뀌어도 발행)

- [ ] **Step 1:** 실패하는 테스트를 작성한다.
  - `Add_FullInventory_ReturnsFalse`: 8개를 넣은 뒤 9번째 Add가 false이고 Count가 8
  - `Add_Duplicate_ReturnsFalse`
  - `Remove_SelectedItem_ClearsSelection`
  - `Select_SameItemTwice_Deselects`
  - `Select_ItemNotHeld_Ignored`: Selected는 null로 남는다.
  - `SetFlag_Twice_EventFiresOnce`
  - `RevealHint_CapsAtThree`: 4번 호출해도 레벨은 3, TotalHintsUsed는 3
  - `Changed_FiresOnInventoryChange`
- [ ] **Step 2:** `tools/unity.sh test EditMode`를 실행해 컴파일 오류로 FAIL하는 것을 확인한다.
- [ ] **Step 3:** 구현한다.
- [ ] **Step 4:** 테스트를 실행해 모두 PASS하는 것을 확인한다.
- [ ] **Step 5:** 커밋한다. `feat(core): game state, flags, inventory, hint levels`

### Task 3: 퍼즐 판정 로직

**Files:** Create `Scripts/Core/SequenceLogic.cs`, `DialLogic.cs`, `CodeLockLogic.cs`. Test `Tests/EditMode/PuzzleLogicTests.cs`

**Interfaces:**
- Produces:
  - `enum SequenceResult { Progress, Wrong, Solved }`. `SequenceLogic(IReadOnlyList<string> answer)`, `SequenceResult Press(string id)`. 틀리면 진행이 초기화되고, 이미 눌린 버튼을 다시 누르면 무시하고 Progress를 반환한다. `IReadOnlyList<string> Pressed`, `bool IsSolved`. 해결된 뒤의 Press는 Solved를 반환하고 상태를 바꾸지 않는다.
  - `DialLogic(int startHour, int startMinute, int targetHour, int targetMinute)`. `int Hour`(1..12 순환), `int Minute`(0..55, 5분 단위 순환), `void AdvanceHour()`, `void AdvanceMinute()`(55에서 0으로 넘어갈 때 시침은 바꾸지 않는다), `bool IsSolved`. 해결된 뒤에는 Advance를 무시한다.
  - `CodeLockLogic(int symbolCount, IReadOnlyList<int> answer)`. `IReadOnlyList<int> Current`(처음엔 전부 0), `void Cycle(int dial)`, `bool TryOpen()`(틀리면 전부 0으로 되돌림), `bool IsSolved`
- 방 1의 값: Sequence 정답 `book_sun, book_wave, book_tree, book_moon`. Dial 시작 7:40, 목표 10:15. CodeLock 기호 배열 `★ ● ▲ ■`(인덱스 0..3), 정답 `▲ ● ■ ★` = `[2,1,3,0]`

- [ ] **Step 1:** 실패하는 테스트를 작성한다.
  - `Sequence_CorrectOrder_Solved`
  - `Sequence_WrongMidway_ResetsAndReturnsWrong`
  - `Sequence_RepeatPress_Ignored`
  - `Dial_From740_To1015_SolvedAfter3HourAnd7MinuteSteps`
  - `Dial_MinuteWrap_DoesNotChangeHour`
  - `Dial_HourWraps12To1`
  - `CodeLock_Answer2130_Opens`
  - `CodeLock_Wrong_ResetsAllToZero`
  - `CodeLock_AfterSolved_CycleIgnored`
- [ ] **Step 2:** 테스트를 실행해 FAIL을 확인한다.
- [ ] **Step 3:** 구현한다.
- [ ] **Step 4:** 테스트를 실행해 PASS를 확인한다.
- [ ] **Step 5:** 커밋한다. `feat(core): sequence, dial and code-lock puzzle logic`

### Task 4: 힌트 진행, 저장, 설정 데이터

**Files:** Create `Scripts/Core/HintProgress.cs`, `JsonFile.cs`, `SaveSerializer.cs`, `SettingsData.cs`. Test `Tests/EditMode/SaveTests.cs`, `HintProgressTests.cs`

**Interfaces:**
- Produces:
  - `readonly struct PuzzleStep(string Id, string SolvedFlag)`. `static string HintProgress.Current(IReadOnlyList<PuzzleStep> steps, GameState s)`는 아직 풀리지 않은 첫 퍼즐의 Id를 반환하고, 전부 풀렸으면 null을 반환한다.
  - `JsonFile<T>(string path)`: `bool Exists`, `T LoadOrDefault(Func<T> fallback)`, `void Save(T value)`, `void Delete()`
    - 파싱에 실패하면 원본을 `path + ".bak"`으로 옮기고 fallback을 반환한다.
    - 저장할 때는 `path + ".tmp"`에 쓴 다음 `File.Replace`(대상이 없으면 `File.Move`)한다.
  - `[Serializable] SaveData { int version = 1; List<string> flags; List<string> items; List<HintEntry> hints; }`, `[Serializable] HintEntry { string puzzleId; int level; }`
  - `static SaveData SaveSerializer.Capture(GameState)`, `static GameState SaveSerializer.Restore(SaveData)`
  - `[Serializable] SettingsData { int width; int height; bool fullscreen = true; float master = 0.8f; float sfx = 1f; float music = 0.7f; string locale = "ko"; }`. width와 height가 0이면 "현재 디스플레이 해상도"라는 뜻이다.

- [ ] **Step 1:** 실패하는 테스트를 작성한다. 테스트용 경로는 `Application.temporaryCachePath` 아래로 한다.
  - `Current_ReturnsFirstUnsolved`
  - `Current_AllSolved_ReturnsNull`
  - `RoundTrip_PreservesFlagsItemsOrderAndHints`
  - `Load_CorruptJson_ReturnsFallbackAndKeepsBak`: 파일 내용을 `"{not json"`으로 넣고, fallback 반환과 `.bak` 존재를 확인한다.
  - `Load_Missing_ReturnsFallback`
  - `Save_LeavesNoTmpFile`
- [ ] **Step 2:** 테스트를 실행해 FAIL을 확인한다.
- [ ] **Step 3:** 구현한다. JSON 처리는 `JsonUtility`를 쓴다. 단, `JsonUtility.FromJson`은 깨진 입력에 예외를 던지거나 null을 반환할 수 있으므로 두 경우를 모두 실패로 처리한다.
- [ ] **Step 4:** 테스트를 실행해 PASS를 확인한다.
- [ ] **Step 5:** 커밋한다. `feat(core): hint progression, atomic json save, settings data`

### Task 5: 폰트, 로컬라이제이션, 문구

**Files:**
- Create: `Assets/Game/Fonts/NotoSansKR-Regular.ttf`, `NotoSansKR-Bold.ttf`, `OFL.txt`, `Assets/Game/Localization/Source/strings.tsv`, `Scripts/Editor/LocalizationImporter.cs`
- Test: `Tests/EditMode/LocalizationTests.cs`

**Interfaces:**
- Produces: `LocalizationImporter.Import()` (실행: `tools/unity.sh run Workshop.EditorTools.LocalizationImporter.Import`). 이 함수는 Locale `ko`(기본)와 `en`을 만들고, String Table Collection `Game`을 만들어 TSV의 모든 행을 넣는다. en 값이 비어 있으면 ko로 fallback한다. UI Toolkit용 FontAsset(동적, Regular/Bold)은 `Assets/Game/Fonts/`에 생성한다.
- 아래 표의 키가 이후 모든 Task에서 쓰는 문자열 ID다.

- [ ] **Step 1:** Noto Sans KR 폰트를 받는다(`https://github.com/notofonts/noto-cjk` 또는 Google Fonts의 static TTF). OFL 원문도 함께 받는다. 파일 출처 URL은 커밋 메시지에 적는다.
- [ ] **Step 2:** `strings.tsv`를 작성한다. en 열은 비운다. 문구는 아래 표 그대로 쓰고, 줄바꿈은 `\n`으로 적는다.

| key | ko |
|---|---|
| ui.title | 시계공의 작업실 |
| ui.new_game | 새로 시작 |
| ui.continue | 이어서 하기 |
| ui.settings | 설정 |
| ui.quit | 종료 |
| ui.resume | 돌아가기 |
| ui.to_title | 타이틀로 |
| ui.hint | 힌트 |
| ui.hint_more | 조금 더 |
| ui.hint_none | 지금은 더 볼 힌트가 없다. |
| ui.close | 닫기 |
| ui.resolution | 해상도 |
| ui.fullscreen | 전체 화면 |
| ui.vol_master | 전체 음량 |
| ui.vol_sfx | 효과음 |
| ui.vol_music | 배경음 |
| ui.language | 언어 |
| ui.confirm_new | 저장된 진행이 지워집니다. 새로 시작할까요? |
| ui.yes | 예 |
| ui.no | 아니요 |
| ui.ending_hints | 힌트 {0}회 사용 |
| msg.wrong_item | 여기에는 쓸 수 없을 것 같다. |
| obj.door | 잠긴 문. 열쇠 구멍이 손가락 마디만큼 크다. |
| obj.door_open | 열쇠가 끝까지 돌아간다. 바깥 공기가 들어온다. |
| obj.clock | 벽시계가 7시 40분에 멈춰 있다. 진자 아래에 작은 문이 있다. |
| obj.clock_solved | 초침이 다시 걷기 시작한다. 진자 문이 열렸다. |
| obj.coat | 기름 얼룩이 밴 작업복. 주머니는 비어 있다. |
| obj.bookshelf | 시계 수리 책이 빽빽하다. 색이 다른 네 권만 책등이 닳아 있다. |
| obj.book_sun | 빨간 책. 책등에 해가 새겨져 있다. |
| obj.book_wave | 파란 책. 책등에 물결이 새겨져 있다. |
| obj.book_tree | 초록 책. 책등에 나무가 새겨져 있다. |
| obj.book_moon | 검은 책. 책등에 달이 새겨져 있다. |
| obj.books_wrong | 책들이 철컥 하고 도로 밀려 나온다. |
| obj.books_solved | 아래 칸 판자가 안쪽으로 미끄러진다. |
| obj.gear_jar | 크기별로 모아 둔 톱니바퀴. 뚜껑에 '수리 대기'라고 적혀 있다. |
| obj.desk | 수리하다 만 회중시계가 뚜껑이 열린 채 놓여 있다. |
| obj.drawer_locked | 서랍이 잠겨 있다. 아주 작은 열쇠 구멍. |
| obj.drawer_open | 서랍이 열렸다. |
| obj.lamp | 전구가 아직 미지근하다. |
| obj.musicbox | 오르골. 태엽 손잡이를 꽂는 구멍만 비어 있다. |
| obj.musicbox_play | 곡이 흐르는 동안 뚜껑의 기호가 하나씩 빛난다. |
| obj.painting | 바닷가 마을 풍경화. 오른쪽 아래 구석에 깨알 같은 글씨가 있다. |
| obj.painting_read | 돋보기로 보니 '10:15'라고 적혀 있다. |
| obj.safe | 금고. 기호 다이얼 네 개와 손잡이가 달려 있다. |
| obj.safe_wrong | 손잡이가 걸린 채 움직이지 않는다. |
| obj.safe_open | 금고 문이 무겁게 열린다. |
| obj.window | 창은 바깥에서 판자로 막혀 있다. 틈으로 새벽빛이 샌다. |
| item.note1 | 구겨진 쪽지 |
| item.note1.text | 해가 뜨면 일을 시작했고,\n물결을 건너 부품을 사 왔고,\n나무 그늘에서 잠깐 쉬었다가,\n달이 뜨면 가게를 닫았다.\n\n하루도 순서가 바뀐 적이 없다. |
| item.note2 | 접힌 쪽지 |
| item.note2.text | 저 그림을 걸던 날 아침,\n벽시계 바늘을 그림 속 시각에 맞춰 두었다.\n네가 처음 이 작업실에 온 날이다. |
| item.note3 | 오르골 아래의 쪽지 |
| item.note3.text | 네 할머니가 고른 곡이다.\n순서를 잊을까 봐 뚜껑에 새겨 두었다. |
| item.note4 | 금고 속 쪽지 |
| item.note4.text | 여기까지 왔으면 이제 혼자서도 고칠 수 있다.\n작업실 열쇠는 너에게 둔다.\n\n멈춘 시계는 버리는 게 아니라 여는 거다. |
| item.small_key | 작은 열쇠 |
| item.small_key.desc | 새끼손가락만 한 놋쇠 열쇠. |
| item.magnifier | 돋보기 |
| item.magnifier.desc | 시계공용 돋보기. 렌즈에 흠집 하나 없다. |
| item.crank | 태엽 손잡이 |
| item.crank.desc | 끝이 네모난 작은 손잡이. 무언가에 꽂아 돌리는 것이다. |
| item.door_key | 문 열쇠 |
| item.door_key.desc | 손바닥만 한 쇠 열쇠. 손때가 묻어 있다. |
| hint.p1.1 | 바닥에 떨어진 쪽지에 하루의 순서가 적혀 있다. |
| hint.p1.2 | 색이 다른 책 네 권의 책등 그림이 쪽지 속 단어와 같다. |
| hint.p1.3 | 해 → 물결 → 나무 → 달 순서로 책을 누른다. |
| hint.p2.1 | 책장에서 나온 열쇠가 맞는 구멍이 방 안에 있다. |
| hint.p2.2 | 작업대 서랍의 열쇠 구멍이 아주 작다. |
| hint.p2.3 | 작은 열쇠를 고른 뒤 작업대 서랍을 누른다. |
| hint.p3.1 | 서랍 속 쪽지가 벽에 걸린 그림을 말하고 있다. |
| hint.p3.2 | 그림 구석의 글씨는 맨눈으로 읽기에 너무 작다. |
| hint.p3.3 | 돋보기를 고른 뒤 풍경화를 누른다. |
| hint.p4.1 | 그림에서 찾은 숫자는 시각이다. |
| hint.p4.2 | 멈춘 벽시계의 바늘은 손으로 돌릴 수 있다. |
| hint.p4.3 | 시침을 10에, 분침을 3(15분)에 맞춘다. |
| hint.p5.1 | 시계 안에서 나온 손잡이를 꽂을 곳이 있다. |
| hint.p5.2 | 작업대 위 오르골에 빈 구멍이 있다. |
| hint.p5.3 | 태엽 손잡이를 오르골에 쓰고, 빛나는 기호의 순서를 본다. |
| hint.p6.1 | 오르골 뚜껑의 기호가 금고 다이얼에도 있다. |
| hint.p6.2 | 오르골에서 빛난 순서대로 다이얼을 맞추고 손잡이를 당긴다. |
| hint.p6.3 | ▲ ● ■ ★ 순서로 맞추고 손잡이를 당긴다. |
| hint.door.1 | 금고에서 나온 열쇠는 크다. |
| hint.door.2 | 큰 열쇠 구멍은 출입문에 있다. |
| hint.door.3 | 문 열쇠를 고른 뒤 출입문을 누른다. |
| ending.1 | 문 밖은 이른 아침이었다. |
| ending.2 | 작업실 열쇠는 이제 내 주머니에 있다. |

- [ ] **Step 3:** `LocalizationTests`를 작성한다. 실패하는 상태에서 시작한다.
  - `Tsv_EveryRowHasKeyAndKo`
  - `Tsv_NoDuplicateKeys`
  - `Tsv_NoDuplicateKoValues_ForObjKeys`: `obj.*` 키끼리 같은 설명 문장이 없어야 한다.
  - `Table_ContainsAllTsvKeys`: Import 후 `Game` 테이블 ko에 TSV의 모든 키가 있다.
- [ ] **Step 4:** `LocalizationImporter`를 구현하고 실행한 다음 테스트를 돌려 PASS를 확인한다.
- [ ] **Step 5:** 커밋한다. `feat(content): Korean copy, localization tables, Noto Sans KR`

### Task 6: 콘텐츠 정의와 진행 가능성 정적 검사

**Files:** Create `Scripts/Runtime/Content/ItemDef.cs`, `PuzzleDef.cs`, `RoomDef.cs`, `Scripts/Editor/ContentBuilder.cs`. Test `Tests/EditMode/ContentTests.cs`

**Interfaces:**
- Produces:
  - `ItemDef : ScriptableObject { string id; LocalizedString name; LocalizedString description; LocalizedString readText; Sprite icon; }`. readText가 비어 있지 않은 아이템은 쪽지이며 확대 보기에서 본문을 보여 준다.
  - `PuzzleDef : ScriptableObject { string id; string solvedFlag; LocalizedString[] hints; }`. hints는 3개다.
  - `RoomDef : ScriptableObject { string id; PuzzleDef[] puzzles; string escapeFlag; ItemDef[] items; }`. `IReadOnlyList<PuzzleStep> Steps`는 puzzles 순서 그대로다.
  - 실행 메서드 `ContentBuilder.Build()`. 생성된 에셋은 `Assets/Game/Content/`에 둔다.
- 방 1의 데이터(정본):

| puzzle id | solvedFlag | 해결 조건 | 보상 |
|---|---|---|---|
| p1 | p1_books | 책 순서 | `secret_open` 플래그 → 작은 열쇠 Pickup이 보임 |
| p2 | p2_drawer | small_key 사용(소모) | 돋보기, note2 Pickup이 보임 |
| p3 | p3_painting | magnifier 사용(소모) | 단서 문구 |
| p4 | p4_clock | Dial 10:15 | crank Pickup이 보임 |
| p5 | p5_musicbox | crank 사용(소모) | 기호 재생, note3 Pickup이 보임 |
| p6 | p6_safe | CodeLock | door_key, note4 Pickup이 보임 |
| door | door_open | door_key 사용(소모) | 엔딩 |

  - 아이템: `note1, note2, note3, note4, small_key, magnifier, crank, door_key`
  - Pickup은 획득할 때 `got_<itemId>` 플래그를 설정한다. note1은 처음부터 바닥에 있다.
- 비고: 책등의 해, 물결, 나무, 달 문양은 스펙 §13에 반영되어 있다.

- [ ] **Step 1:** `ContentTests`를 작성한다. 실패하는 상태에서 시작한다.
  - `Room01_HasSevenPuzzlesInOrder`(p1..p6, door)
  - `Room01_EveryPuzzleHasThreeHints`
  - `Room01_EveryItemHasNameAndDesc`
  - `Room01_ChainIsCompletable`: 테스트 안에 의존 그래프(퍼즐 → 필요 아이템 → 그 아이템을 주는 퍼즐)를 표로 두고, 각 퍼즐이 필요로 하는 아이템이 반드시 그보다 앞선 퍼즐의 보상인지 검사한다. 이 테스트가 소프트락 정적 검사 역할을 한다.
- [ ] **Step 2:** 구현하고 `ContentBuilder.Build`를 실행한 뒤 테스트를 돌려 PASS를 확인한다.
- [ ] **Step 3:** 커밋한다. `feat(content): room 01 item/puzzle definitions with completability check`

### Task 7: 게임 세션과 상호작용 컴포넌트

**Files:**
- Create `Scripts/Runtime/GameSession.cs`
- Create `Interaction/Interactable.cs`, `Examinable.cs`, `Pickup.cs`, `ItemUseTarget.cs`, `FlagVisibility.cs`
- Create `Puzzles/SequencePuzzle.cs`, `SequenceButton.cs`, `DialPuzzle.cs`, `DialHand.cs`, `CodeLockPuzzle.cs`, `CodeDial.cs`, `CodeHandle.cs`, `Feedback.cs`
- Test `Tests/PlayMode/InteractionTests.cs`. 테스트는 코드로 최소 씬을 구성한다.

**Interfaces:**
- Consumes: Task 2~6
- Produces:
  - `GameSession : MonoBehaviour`: `static GameSession Current`, `GameState State`, `RoomDef Room`, `event Action<LocalizedString> Message`, `void Say(LocalizedString)`, `void Begin(bool continueSave)`, `void Escape()`(escapeFlag를 설정하고 `Escaped` 이벤트를 발행한 뒤 저장 파일을 삭제), `event Action Escaped`
    - `State.Changed`가 발행되면 저장 파일 `persistentDataPath/save.json`에 자동 저장한다.
    - `SavePathOverride`(테스트용 static string)가 있다.
  - `abstract Interactable : MonoBehaviour`: `LocalizedString description`, `string zoomView`(비어 있으면 줌 없음), `virtual bool IsInteractive`, `abstract void Click()`
  - `Examinable`: 설명을 보여 주고, zoomView가 있으면 그 뷰로 이동한다.
  - `Pickup { ItemDef item; }`: Add에 성공하면 `got_<id>`를 설정하고 획득 연출을 재생한다.
  - `ItemUseTarget { string requiredItem; string successFlag; bool consumeOnSuccess; LocalizedString lockedText; LocalizedString successText; UnityEvent onSuccess; }`
    - 선택된 아이템이 맞으면 성공 처리한다. 틀리면 `msg.wrong_item`을 보여 주고, 선택된 아이템이 없으면 lockedText를 보여 준다.
    - 아이템을 쓰려고 시도한 뒤에는 결과와 관계없이 선택을 해제한다.
    - successFlag가 이미 있으면 successText만 보여 준다.
  - `FlagVisibility { string showWhen; string hideWhen; GameObject[] targets; }`. 시작할 때와 FlagSet이 발행될 때마다 적용한다.
  - 퍼즐 컴포넌트는 Task 3의 Logic을 감싸고, 해결되면 `PuzzleDef.solvedFlag`를 설정한다. 오답에는 `Feedback.Shake(transform)`를 실행한다(소리는 Task 12에서 같은 지점에 연결).
  - `DialPuzzle`은 시작할 때 Logic 상태를 시계 바늘 각도로 반영하고, 해결된 상태로 로드되면 10:15 각도로 둔다.
  - `CodeLockPuzzle`은 오르골의 `MusicBoxDisplay.Play(int[] order)`와 같은 기호 배열을 쓴다. MusicBoxDisplay는 이 Task에서 만든다. 기호 4개를 0.6초 간격으로 발광시키고 재생할 때마다 반복할 수 있다.

- [ ] **Step 1:** 실패하는 PlayMode 테스트를 작성한다.
  - `Pickup_AddsItem_SetsGotFlag_Hides`
  - `ItemUseTarget_WrongItem_ShowsWrongMsg_KeepsItem_ClearsSelection`(Review Focus 3)
  - `ItemUseTarget_Correct_Consumes_SetsFlag`
  - `FlagVisibility_AppliesOnLoad`: 플래그가 있는 상태로 세션을 시작하면 처음부터 보인다(Review Focus 1).
  - `Sequence_WrongOrder_CanRetryAndSolve`
  - `Session_ContinueRestoresInventoryAndFlags`(Review Focus 1)
- [ ] **Step 2:** `tools/unity.sh test PlayMode`를 실행해 FAIL을 확인한다.
- [ ] **Step 3:** 구현한다.
- [ ] **Step 4:** 테스트를 실행해 PASS를 확인한다. EditMode 테스트도 다시 돌려 PASS를 확인한다.
- [ ] **Step 5:** 커밋한다. `feat(runtime): session, autosave, interactables, puzzle components`

### Task 8: 시점 이동과 마우스 입력

**Files:** Create `Scripts/Runtime/View/ViewPoint.cs`, `ViewController.cs`, `Interaction/InteractionController.cs`, `Interaction/Highlight.cs`. Test `Tests/PlayMode/ViewTests.cs`

**Interfaces:**
- Produces:
  - `ViewPoint { string id; string parentId; string leftId; string rightId; float fov = 50; }`. 벽 뷰는 parentId가 비어 있다. 줌 뷰는 left와 right가 비어 있다.
  - `ViewController`: `string CurrentId`, `bool IsTransitioning`, `void GoTo(string id)`, `void Back()`, `void TurnLeft()`, `void TurnRight()`, `event Action<ViewPoint> Changed`
    - 벽에서 벽으로 갈 때는 0.25초 페이드아웃, 이동, 0.25초 페이드인을 한다. 페이드는 이 Task에서 정의하는 `interface IFader { IEnumerator FadeOut(float s); IEnumerator FadeIn(float s); }`를 통해 처리한다. 구현은 Task 10에서 하고, 연결되지 않았으면 즉시 이동한다.
    - 줌은 SmoothStep 보간으로 0.4초 동안 이동한다.
    - 전환 중에는 다른 호출을 무시한다.
    - 벽 뷰 id: `wall_n`, `wall_e`, `wall_s`, `wall_w`. 줌 뷰 id: `zoom_clock`, `zoom_shelf`, `zoom_desk`, `zoom_painting`, `zoom_safe`
  - `InteractionController`: Input System의 `Mouse.current`로 레이캐스트한다.
    - 레이어 `Interactable`만 대상으로 한다.
    - 호버하면 `Highlight`(MaterialPropertyBlock의 `_EmissionColor` 0.15 승압)를 켜고 커서 텍스처를 바꾼다.
    - `ViewController.IsTransitioning`이 true이거나 `static Func<bool> PointerBlocked`가 true를 반환하면 무시한다. 기본값은 false를 반환하는 함수이고, Task 10의 UiBlocker가 이 값을 설정한다.
    - 테스트용 `void ClickFor(Interactable)`이 같은 경로를 탄다.
    - 우클릭은 `ViewController.Back()`이다.

- [ ] **Step 1:** 실패하는 테스트를 작성한다.
  - `TurnRight_FromNorth_GoesEast_AndWraps`(n→e→s→w→n)
  - `GoTo_DuringTransition_Ignored`(Review Focus 2)
  - `Back_FromZoom_ReturnsToParentWall`
  - `Click_DuringTransition_Ignored`(Review Focus 2)
  - `DoubleClick_PickupAddedOnce`
- [ ] **Step 2:** 테스트를 실행해 FAIL을 확인한다.
- [ ] **Step 3:** 구현한다.
- [ ] **Step 4:** 테스트를 실행해 PASS를 확인한다.
- [ ] **Step 5:** 커밋한다. `feat(runtime): wall/zoom camera navigation and mouse interaction`

### Task 9: 방 1 씬 생성(지오메트리, 조명, 연결)

**Files:** Create `Scripts/Editor/RenderSetup.cs`, `RoomBuilder.cs`, `ViewCapture.cs`. 생성물: `Assets/Game/Scenes/Room01.unity`, URP 에셋, 머티리얼

**Interfaces:**
- Consumes: Task 6~8의 모든 컴포넌트와 Task 6의 콘텐츠 에셋
- Produces: 실행 메서드 `RenderSetup.Apply()`, `RoomBuilder.Build()`, `ViewCapture.CaptureAll(string outDir)`(모든 ViewPoint를 1920×1080으로 렌더링해 `<id>.png`로 저장)

- [ ] **Step 1:** `RenderSetup`를 작성한다.
  - URP 에셋과 렌더러를 생성하고 프로젝트에 할당한다. 그림자는 소프트, HDR을 쓴다.
  - Global Volume: Tonemapping ACES, Bloom(threshold 1.1, intensity 0.4), Vignette 0.3, Color Adjustments(post exposure −0.2, 약간 따뜻한 color filter), Film Grain 약하게
- [ ] **Step 2:** `RoomBuilder`를 작성한다.
  - **외형과 로직을 분리한다.** 오브젝트마다 씬에는 로직 루트(Interactable, 콜라이더, FlagVisibility, ViewPoint 참조)를 두고, 그 자식으로 `Assets/Game/Art/Props/<objectId>.prefab`(벽, 바닥, 몰딩은 `Art/Room/`)을 인스턴스로 넣는다. 프리팹이 없으면 아래 규칙의 기본 도형으로 임시 외형을 만들어 저장하고, 있으면 그대로 쓴다.
  - 움직이는 부위(서랍 본체, 비밀칸 판자, 시계 바늘, 금고 다이얼, 문짝)는 프리팹 안의 이름 규칙(`Drawer`, `Panel`, `HourHand`, `MinuteHand`, `Dial0..3`, `Door`)으로 찾는다. 이 규칙은 `Assets/Game/Art/README.md`에 표로 적는다.
  - 콜라이더는 외형 프리팹의 Renderer bounds로 자동 계산한다. 모델을 바꾸고 RoomBuilder를 다시 실행하면 클릭 영역도 함께 맞춰진다.
  - 방은 6m × 6m × 3m다. 벽에는 목재 판넬 하단, 벽지 상단, 몰딩을 기본 도형으로 만든다.
  - 머티리얼은 URP/Lit을 쓰고 팔레트는 짙은 호두나무, 녹청 황동, 바랜 녹색 벽지, 크림색 종이다. 순수한 흰색이나 검은색은 쓰지 않는다.
  - 조명은 작업 램프 스폿라이트(따뜻한 2700K, 그림자 켬), 창틈 새벽빛(차가운 6500K 좁은 스폿), 약한 앰비언트다.
  - 오브젝트 배치는 스펙 §7을 따른다.
    - 북쪽: 출입문, 벽시계, 외투
    - 동쪽: 책장(색 책 4권 + 일반 책 다수, 비밀칸), 톱니바퀴 병
    - 남쪽: 작업대(서랍, 회중시계, 램프, 오르골), 바닥의 note1
    - 서쪽: 풍경화, 금고, 막힌 창
  - 모든 Interactable에 Task 5의 키를 연결하고 콜라이더와 레이어를 지정한다. 서랍과 비밀칸은 FlagVisibility와 열림 애니메이션(0.5초 이동)으로 처리한다.
  - 문양(해, 물결, 나무, 달)과 오르골 및 금고의 기호(★●▲■)는 TextMeshPro가 아닌 3D 표시가 필요하므로, 도형 조합 메시나 기호 텍스처를 쓴 쿼드로 만든다.
- [ ] **Step 3:** 실행한다. `tools/unity.sh run Workshop.EditorTools.RenderSetup.Apply && tools/unity.sh run Workshop.EditorTools.RoomBuilder.Build && tools/unity.sh run Workshop.EditorTools.ViewCapture.CaptureAll`(출력은 `Logs/captures/`).
- [ ] **Step 4:** **시각 검토.** 캡처 PNG 9장을 모두 열어 확인한다. 기준은 다음과 같다.
  - 각 뷰에서 그 뷰의 단서 오브젝트가 화면 안에 있다.
  - 완전히 검은 영역이나 날아간 하이라이트가 없다.
  - 문양과 기호를 판별할 수 있다.
  - 벽이 비어 보이지 않는다.

  기준에 맞지 않으면 RoomBuilder를 고치고 다시 실행한다.
- [ ] **Step 5:** 교체 검증 테스트 `RoomBuilder_KeepsExistingArtPrefab`(EditMode)를 작성한다. `Art/Props/clock.prefab`을 다른 메시로 바꾼 뒤 Build를 다시 실행했을 때, 프리팹이 그대로 남아 있고 씬의 시계가 새 메시를 쓰며 콜라이더가 새 bounds에 맞는지 확인한다. 이어서 기존 테스트를 모두 다시 실행해 PASS를 확인한다.
- [ ] **Step 6:** 커밋한다. `feat(scene): generated room 01 with lighting and post-processing`. 캡처 이미지는 커밋하지 않는다.

### Task 10: 게임 내 UI(HUD, 인벤토리, 메시지, 아이템 보기, 힌트)

**Files:** Create `Assets/Game/UI/Theme.uss`, `Hud.uxml`, `ItemViewer.uxml`, `HintPanel.uxml`, `Scripts/Runtime/UI/HudView.cs`, `InventoryBarView.cs`, `MessageView.cs`, `ItemViewerView.cs`, `HintPanelView.cs`, `ScreenFader.cs`, `UiBlocker.cs`. 생성물: `PanelSettings.asset`(RoomBuilder와 TitleBuilder가 생성). Test `Tests/PlayMode/UiTests.cs`

**Interfaces:**
- Consumes: GameSession, ViewController, Inventory, HintProgress
- Produces: `ScreenFader : IFader`(ViewController에 연결), `UiBlocker`(`InteractionController.PointerBlocked`에 UI Toolkit 패널 피킹 결과를 설정), `HintPanelView.Open()`

- [ ] **Step 1:** `Theme.uss`를 작성한다.
  - 색상 변수: 배경 `#1b1612` 투명도 85%, 종이 `#e9dfc7`, 잉크 `#2b221b`, 강조 황동 `#c9a45c`, 비활성 `#7a6d5c`
  - 폰트는 Noto Sans KR이다.
  - 버튼은 테두리 1px 황동색이고, 호버하면 배경이 5% 밝아지고, 누르면 1px 아래로 내려간다. 모든 버튼에 호버와 클릭 효과음을 붙인다.
  - PanelSettings는 Scale With Screen Size, 기준 1920×1080, match 0.5다.
- [ ] **Step 2:** 레이아웃을 스펙 §6 스케치대로 만든다.
  - 좌우와 아래 화살표는 현재 뷰에 해당 이동이 있을 때만 보인다.
  - 인벤토리 슬롯은 8칸이다. 선택된 슬롯은 황동 테두리와 살짝 떠오르는 효과로 표시한다. 획득하면 아이콘이 0.3초 팝인한다.
  - 메시지 박스는 0.15초 페이드인한다. 다음 클릭 또는 4초 후에 사라진다.
  - 아이템 아이콘은 Task 9의 ViewCapture 방식으로 3D 모델을 256px로 렌더링한 스프라이트다. ContentBuilder가 ItemDef.icon에 연결한다.
- [ ] **Step 3:** 아이템 보기를 만든다. 슬롯을 더블클릭하면 열린다. 쪽지는 종이 카드에 readText를 보여 주고, 그 외 아이템은 큰 아이콘, 이름, 설명을 보여 준다.
- [ ] **Step 4:** 힌트 패널을 만든다.
  - `HintProgress.Current`의 퍼즐에서 이미 공개한 힌트 단계까지 보여 준다. [조금 더]를 누르면 `RevealHint`를 호출한다.
  - 모든 퍼즐이 풀렸으면 `ui.hint_none`을 보여 준다.
- [ ] **Step 5:** 실패하는 테스트를 작성한 뒤 구현한다.
  - `ClickOnInventorySlot_DoesNotClickWorldBehind`(Review Focus 5)
  - `HintPanel_ShowsCurrentPuzzleHints_AndReveals`
  - `Arrows_HiddenInZoomExceptBack`
  - `SelectingSlot_SetsInventorySelected`
- [ ] **Step 6:** 테스트를 실행해 PASS를 확인한다. `ViewCapture.CaptureAll`에 HUD 포함 옵션을 추가한다. `PanelSettings.targetTexture`로 UI를 렌더텍스처에 그린 뒤 뷰 이미지에 합성한다. 이 캡처로 HUD를 시각 검토한다.
- [ ] **Step 7:** 커밋한다. `feat(ui): HUD, inventory bar, item viewer, hint panel`

### Task 11: 타이틀, 일시정지, 설정, 엔딩

**Files:** Create `UI/Title.uxml`, `PauseMenu.uxml`, `Settings.uxml`, `Ending.uxml`, `Confirm.uxml`, `Scripts/Runtime/UI/TitleView.cs`, `PauseMenuView.cs`, `SettingsView.cs`, `EndingView.cs`, `Scripts/Runtime/Settings/SettingsService.cs`, `Scripts/Editor/TitleBuilder.cs`. Test `Tests/PlayMode/MenuTests.cs`

**Interfaces:**
- Consumes: `JsonFile<SettingsData>`(`persistentDataPath/settings.json`), `GameSession.Begin`, `GameSession.Escaped`
- Produces: `SettingsService.Current`, `SettingsService.Apply(SettingsData)`(Screen.SetResolution, AudioMixer 파라미터, `LocalizationSettings.SelectedLocale`), 씬 이름 `Title`과 `Room01`(BuildSettings 순서 0, 1)

- [ ] **Step 1:** 타이틀 화면을 만든다.
  - 배경은 방 1의 북쪽 벽을 어둡게 블러 처리한 정지 화면(카메라와 Volume의 Depth of Field)이다.
  - 버튼은 [이어서 하기](세이브가 있을 때만), [새로 시작](세이브가 있으면 `ui.confirm_new` 확인), [설정], [종료]다.
- [ ] **Step 2:** 일시정지 메뉴(ESC 또는 ≡)를 만든다. 항목은 [돌아가기], [설정], [타이틀로]다. 메뉴가 열려 있으면 월드 입력을 막는다.
- [ ] **Step 3:** 설정 화면을 만든다.
  - 해상도 목록은 `Screen.resolutions`에서 중복을 제거해 만든다.
  - 전체 화면 토글, 볼륨 슬라이더 3개(선형 0..1을 dB로 변환, 0이면 −80dB), 언어(ko/en)가 있다.
  - 변경은 즉시 적용하고 저장한다.
- [ ] **Step 4:** 엔딩을 만든다.
  - `Escaped` 이벤트를 받으면 문이 열리는 애니메이션(1초) 뒤 화면을 흰빛으로 2초 페이드한다.
  - 이어서 `ending.1`과 `ending.2`를 한 줄씩 1.5초 간격으로 페이드인하고, `ui.ending_hints`를 보여 준다.
  - 클릭하면 타이틀로 간다.
- [ ] **Step 5:** 실패하는 테스트를 작성한 뒤 구현한다.
  - `Title_ContinueHidden_WhenNoSave`
  - `Settings_CorruptFile_LoadsDefaults`(Review Focus 4)
  - `Settings_VolumeZero_MapsToMinus80dB`
  - `Escape_DeletesSave_ShowsEnding`
- [ ] **Step 6:** 테스트를 실행해 PASS를 확인한다.
- [ ] **Step 7:** 커밋한다. `feat(ui): title, pause, settings, ending flow`

### Task 12: 오디오

**Files:** Create `tools/gen_audio.py`, `Scripts/Runtime/Audio/AudioService.cs`, `Scripts/Runtime/Audio/Sfx.cs`. 생성물: `Assets/Game/Audio/*.wav`, `Main.mixer`(그룹: Master, SFX, Music)

**Interfaces:**
- Produces: `enum Sfx { UiHover, UiClick, Examine, Pickup, Unlock, Wrong, Solve, DrawerOpen, BookPush, ClockTick, DialTurn, SafeOpen, DoorOpen }`, `AudioService.Play(Sfx)`, `AudioService.PlayMusicBox()`, `AudioService.StartAmbience()`. 이전 Task의 피드백 지점에 이 호출을 연결한다.

- [ ] **Step 1:** `gen_audio.py`를 작성한다. 표준 라이브러리 `wave`와 `math`만 쓰고, 44.1kHz 16bit 모노로 만든다.
  - 클릭 계열: 짧은 노이즈 버스트에 감쇠를 준다.
  - 금속 계열(Unlock, SafeOpen): 비조화 배음 3개에 감쇠를 준다.
  - Solve: 장3화음 아르페지오
  - 오르골 곡: 8마디, 오르골 음색(사인파 + 2배음, 빠른 어택, 1.2초 감쇠), 다장조 4/4, 기호 발광 타이밍과 맞추기 위해 기호 하나당 2마디
  - 앰비언스: 60초 루프. 1Hz 시계 째깍 소리 + 저역 룸톤. 루프 지점에서 클릭 소리가 나지 않게 한다.
  - 모든 파일의 피크는 −3dBFS 이하로 맞춘다.
- [ ] **Step 2:** `python3 tools/gen_audio.py Assets/Game/Audio`를 실행한다. 기대 결과: 15개 파일. `afinfo`로 샘플레이트를 확인한다.
- [ ] **Step 3:** AudioService와 믹서를 만들고, Task 7·10·11의 모든 피드백 지점에 연결한다.
  - 버튼 호버/클릭
  - 오브젝트 조사, 획득, 오답, 해결
  - 서랍, 책, 시계, 금고, 문
- [ ] **Step 4:** 테스트를 실행한다. `AllSfxEnumValues_HaveClip`(EditMode)를 추가하고 전체를 돌려 PASS를 확인한다.
- [ ] **Step 5:** 커밋한다. `feat(audio): synthesized sfx, music box theme, ambience, mixer`

### Task 13: 처음부터 끝까지 자동 플레이 테스트

**Files:** Test `Tests/PlayMode/PlaythroughTests.cs`

**Interfaces:**
- Consumes: `InteractionController.ClickFor`, `Inventory.Select`, 씬 `Room01`

- [ ] **Step 1:** 테스트를 작성한다.
  - `FullPlaythrough_ReachesEnding`: note1 획득 → 책 4권 순서대로 → small_key 획득 후 서랍에 사용 → 돋보기와 note2 획득 → 돋보기를 그림에 사용 → 시침 3번, 분침 7번 → crank 획득 후 오르골에 사용 → 다이얼 [2,1,3,0] + 손잡이 → door_key 획득 후 문에 사용. 마지막에 `Escaped`가 발행되고 save.json이 없어야 한다.
  - `Playthrough_WithWrongAttemptsEverywhere_StillCompletes`: 퍼즐마다 오답을 한 번씩 섞어도 완료된다.
  - `Playthrough_QuitAndContinue_AfterEachPuzzle`: 퍼즐을 하나 풀 때마다 씬을 다시 로드하고 Continue한 뒤 계속 진행해도 완료된다(Review Focus 1).
  - `NoInteractableHasEmptyDescription`: 씬의 모든 Interactable에 설명 키가 연결돼 있다.
- [ ] **Step 2:** 테스트를 실행한다. 실패하면 원인을 해당 Task의 코드에서 고친다.
- [ ] **Step 3:** 커밋한다. `test: end-to-end playthrough, resume and wrong-attempt coverage`

### Task 14: 빌드와 최종 품질 점검

**Files:** Create `Scripts/Editor/BuildScript.cs`, `tools/unity.sh build`

**Interfaces:**
- Produces: `BuildScript.BuildMac()`는 `Builds/mac/ClockmakersWorkshop.app`을, `BuildScript.BuildWindows()`는 `Builds/win/ClockmakersWorkshop.exe`를 만든다. 둘 다 빌드 전에 Bootstrap 이후 생성기 전체(Localization, Content, Render, Room, Title)를 다시 실행한다.

- [ ] **Step 1:** BuildScript를 작성한다. 빌드 결과가 `Succeeded`가 아니면 종료 코드 1을 반환한다.
- [ ] **Step 2:** `tools/unity.sh build mac`과 `tools/unity.sh build win`을 실행한다. 기대 결과: 두 산출물이 모두 존재하고 로그에 error가 0건이다.
- [ ] **Step 3:** 비율별 검사를 한다. ViewCapture로 1920×1200(16:10)과 2560×1080(21:9)에서 모든 뷰와 HUD를 캡처해 열어 본다. 기준은 Task 9와 같고, 추가로 UI 요소가 잘리거나 겹치지 않아야 한다. 문제가 있으면 수정한다.
- [ ] **Step 4:** macOS 빌드를 실행한다(`open Builds/mac/ClockmakersWorkshop.app`). computer-use로 타이틀부터 엔딩까지 직접 한 번 플레이하며 다음을 확인한다.
  - 반응 없는 클릭이 없다.
  - 문구 오탈자가 없다.
  - 소리 크기가 균형 잡혀 있다.
  - 전환이 매끄럽다.

  발견한 문제는 고치고 해당 테스트를 추가한다.
- [ ] **Step 5:** 전체 테스트(EditMode와 PlayMode)를 실행해 PASS를 확인한다.
- [ ] **Step 6:** 커밋한다. `build: macOS and Windows player builds`
