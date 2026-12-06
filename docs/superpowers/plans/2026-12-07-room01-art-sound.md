# Room 01 Art & Sound Replacement Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace every placeholder prop of room 01 with a Blender-built model on one shared material kit, and replace the synthesized sound effects with soundbox-made sounds the user picks by ear.

**Architecture:** Each prop is a Python script run by headless Blender (`tools/blender/run.sh`) on a shared kit (materials table, shape helpers, collision boxes, FBX export, previews, self-check against `props.json` extracted from today's placeholders). Unity imports `Art/Models/*.fbx` through a postprocessor and `PropModels.Build` turns each into the existing `Props/<id>.prefab`; `RoomBuilder.Build` then places them as before. Sounds come from soundbox (Mirli) and the existing foley mastering, and enter the game only after the user picks.

**Tech Stack:** Blender 5.3 (`/Applications/Blender.app/Contents/MacOS/Blender -b`), Python inside Blender (bpy, bmesh), Unity 6000.6.12f1 URP 17.6 (C#, NUnit via `tools/unity.sh`), soundbox/Mirli (Node 25, audio.cpp, Metal), Python 3 venv `tools/.venv` (numpy, scipy, pedalboard, pyloudnorm).

**Spec:** `docs/superpowers/specs/2026-12-07-room01-art-sound-design.md`

## Global Constraints

- Prop frame: origin on the floor in front of the wall; +X viewer's right, +Y up, -Z into the room; metres (`Assets/Game/Art/README.md`). FBX export only through `kit.export` (`tools/blender/kit/__init__.py`): `axis_forward="Z"`, `axis_up="Y"`, `bake_space_transform=True`, `apply_scale_options="FBX_SCALE_ALL"`, plus the matrix correction that keeps props facing -Z with every part's children in place.
- Moving-part names, pivots and rest directions from the README table are unchanged; clue textures `painting.png`, `painting_lens.png`, `clock_face.png`, `symbol_*.png`, `emblem_*.png` are used as they are; music box lid and safe dials both use `symbol_*` textures.
- Self-check limits: outer size within ±10% of `props.json`; part pivots within 5 mm; triangles ≤ 20,000 per large prop, ≤ 5,000 per small prop (items, notes, jar, watch, keys, crank, magnifier), ≤ 250,000 for the room.
- Texture density: box-projected UVs, 1 UV unit = 0.5 m; kit textures 1024² (floor, wallpaper 2048²); kit materials use tiling 1.
- Material slot names must exist in `tools/blender/kit/materials.json`; emissive materials (`bulb`, `lantern_glass`, `dawn_glow`) sit on their own objects; renderers using a material with `"shadows": false` cast no shadows.
- Colliders come only from `COL_<name>` boxes in the model; no MeshCollider; a clickable part's boxes wrap only its own mesh; container openings stay free.
- Unity batch only when the editor is closed (`pgrep -fl "Unity.app/Contents/MacOS/Unity"` empty; otherwise ask the user); one Unity process at a time; at most 3 headless Blenders at once.
- Sounds: 13 effects (`Sfx` enum) + `ambience` are candidates; `music_box` stays synthesized (current or foley version, 12 s timing). Mastering targets = `tools/sfx/foley.py` `MASTER` LUFS, true peak ≤ −3 dBTP. Nothing enters `Assets/Game/Audio` before the user picks.
- Every shipped sound has a line in `Assets/Game/Audio/CREDITS.md` (model, licence, prompt, seed); Stable Audio lines carry "Stability AI Community License — free under USD 1M annual revenue; commercial use requires registration".
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. No push without asking.

## Review Focus

1. An item inside a container (drawer, shelf compartment, safe, clock case) must be clickable from its close-up — `ViewTests.EveryInteractable_IsHittableFromItsView` (Task 9) and the playthroughs.
2. Hovering a prop whose renderer has several materials keeps each slot's own glow — `InteractionTests.Highlight_MultiMaterialRenderer_KeepsEachSlotsEmission` (Task 4).
3. Lamp, lantern and sconce lights are not swallowed by their own mesh's shadow — `PropModelsTests.Build_TurnsOffShadows_ForNoShadowMaterials` (Task 4) + capture review (Task 9).
4. Clues stay legible at 16:9, 16:10 and 21:9 in their close-ups — capture review checklist (Task 9).
5. No sound sticks out in level — `tools/sfx/tests/test_soundbox_pass.py::test_masters_hit_targets` (Task 10).

---

### Task 1: Extract the prop spec from the placeholders

**Files:**
- Create: `Assets/Game/Scripts/Editor/PropSpec.cs`
- Create: `tools/blender/spec/props.json` (generated, committed)
- Test: `Assets/Game/Tests/EditMode/PropSpecTests.cs`

**Interfaces:**
- Produces: `PropSpec.Export()` (batch entry) and `PropSpec.Describe(string scenePath) -> string` (JSON). JSON shape: `{ "<id>": { "size": [x,y,z], "center": [x,y,z], "small": bool, "parts": { "<part>": { "pivot": [x,y,z], "euler": [x,y,z], "size": [x,y,z], "center": [x,y,z] } }, "anchors": { "<childPropId>": [x,y,z] }, "lights": [[x,y,z], ...] } }` — all in the prop's local frame; `anchors` = local positions of props placed under this prop by `RoomBuilder` (e.g. `workbench.music_box`), `lights` = local positions of Light components under or placed for this prop (desk lamp, lantern, sconce). `room_shell` is included.

- [ ] **Step 1:** Write `PropSpecTests.Describe_ListsEveryPropWithReadmeParts`: build the room into a temp art root (as `RoomBuilderTests` does), call `Describe`, parse it, assert 23 ids (22 props + `room_shell`), assert `wall_clock.parts` has `HourHand`, `MinuteHand`, `PendulumDoor`, `safe.parts` has `Door`, `Dial0`..`Dial3`, `Handle`, `bookshelf.parts` has `Book_sun`, `Book_wave`, `Book_tree`, `Book_moon`, `Panel`, `workbench.parts` has `Drawer`, `workbench.anchors` has `music_box`, `desk_lamp.lights` has 1 entry, every `size` component > 0.
- [ ] **Step 2:** Run `tools/unity.sh test EditMode PropSpecTests` → FAIL (type missing).
- [ ] **Step 3:** Implement `PropSpec` (open the built scene, read each prop instance's `LocalBounds`, parts via `ArtKit.Part`, children props and lights); `Export()` writes `tools/blender/spec/props.json` from `RoomBuilder.DefaultScenePath`.
- [ ] **Step 4:** Run the test → PASS; run `tools/unity.sh run Workshop.EditorTools.PropSpec.Export` → file exists with 23 ids.
- [ ] **Step 5:** Commit `feat(art-tools): extract prop sizes, parts and anchors from the placeholders`.

### Task 2: Material table and Unity MaterialKit

**Files:**
- Create: `tools/blender/kit/materials.json`
- Create: `Assets/Game/Scripts/Editor/MaterialKit.cs`
- Test: `Assets/Game/Tests/EditMode/MaterialKitTests.cs`

**Interfaces:**
- Produces: `materials.json` = `{ "materials": [ { "name": str, "color": [r,g,b], "metallic": f, "smoothness": f, "maps": bool, "emission": [r,g,b] (all zero = none), "shadows": bool, "transparent": bool, "texture": "<clue texture name>" or "", "cutout": bool } ] }` — a list so Unity's `JsonUtility` reads it directly. Starts with every material `RoomArt` creates (values copied from `RoomArt.cs:21-58`, `maps: true` for walnut, dark_walnut, brass, iron, paper, coat, floor, wallpaper, ceiling, cream) plus `ebony`, `felt`, `clear_glass` (transparent, shadows false). `bulb`, `lantern_glass`, `dawn_glow`, `dark_glass`, `clear_glass` have `shadows: false`.
- Produces: `MaterialKit.Apply()` (batch entry; also called first by `PropModels.Build`), `MaterialKit.Load() -> IReadOnlyDictionary<string, MaterialKit.Entry>`, `MaterialKit.CastsShadows(string materialName) -> bool`. Maps are read from `Assets/Game/Art/Textures/kit/<name>_albedo.png` (smoothness in alpha) and `<name>_normal.png`; a missing map file leaves the slot empty (Task 3 bakes them).

- [ ] **Step 1:** Write tests: `Apply_SetsMetallicAsScalar_WithoutGlossMap` (brass `_Metallic` 0.35, `_MetallicGlossMap` null); `Apply_WithMaps_UsesAlbedoAlphaForSmoothness_AndNormalMap` (temp kit with a 4×4 albedo/normal pair: `_SmoothnessTextureChannel` = 1, `_BumpMap` set, keyword `_NORMALMAP` on, tiling (1,1)); `Apply_Transparent_RendersInTransparentQueue` (`clear_glass` renderQueue ≥ 3000); `Table_CoversEveryMaterialRoomArtUses` (every `.mat` currently in `Art/Materials` has a table entry); `CastsShadows_FalseForBulb`.
- [ ] **Step 2:** Run `tools/unity.sh test EditMode MaterialKitTests` → FAIL.
- [ ] **Step 3:** Implement `MaterialKit` (`JsonUtility.FromJson` into `[Serializable] class Table { public Entry[] materials; }`; URP Lit property names as in `ArtKit.Mat`).
- [ ] **Step 4:** Run → PASS; run EditMode full suite → 64 + new tests pass.
- [ ] **Step 5:** Commit `feat(art-tools): one material table for Blender and Unity`.

### Task 3: Blender kit, texture bake and runner

**Files:**
- Create: `tools/blender/kit/__init__.py`, `tools/blender/kit/bake.py`, `tools/blender/run.sh`
- Create: `tools/blender/tests/run_tests.py`, `tools/blender/tests/test_kit.py`
- Create: `Assets/Game/Art/Textures/kit/*.png` (generated, committed)
- Modify: `.gitignore` (keep `tools/blender/out/`)

**Interfaces:**
- Consumes: `props.json` (Task 1), `materials.json` (Task 2).
- Produces (module `kit`): `reset(scene_name)`; `mat(name) -> bpy.types.Material` (preview shading from the table; name must exist, else `KeyError`); `box(name, size, center, bevel=0.002, mat=...)`, `cyl(name, radius, depth, center, axis='Z', segments=32, bevel=0.001, mat=...)`, `plank`, `moulding(profile, path)` helpers returning objects; `decal(name, size, center, normal, mat)` for clue textures; `uv_box(obj, metres_per_uv=0.5)`; `part(name, objects, pivot) -> Empty` (parents objects under an empty named `name` at `pivot`); `col(name, size, center, parent=None)` (creates `COL_<name>` box, hidden in renders); `root(id) -> Empty`; `export(id)` → `Assets/Game/Art/Models/<id>.fbx`; `render(id, shots=("front","three_quarter","close"))` → `tools/blender/out/<id>/*.png` with a fixed light rig and a 10 cm scale bar; `check(id) -> list[str]` (empty = pass) implementing every Global Constraints self-check.
- Produces: `tools/blender/run.sh <id> [build] [check] [export] [render]` runs `tools/blender/props/<id>.py` headless; exits non-zero if `check` reports anything. `kit/bake.py` bakes each `maps: true` material to `Textures/kit/<name>_albedo.png` (smoothness in A) and `<name>_normal.png`, tileable.

- [ ] **Step 1:** Write `test_kit.py` (unittest, runs inside Blender): `test_check_passes_for_a_good_prop` (synthetic prop `t_good` registered in a temp spec dict with matching size/parts/COL), `test_check_reports_missing_part`, `test_check_reports_size_out_of_tolerance` (size × 1.2), `test_check_reports_emissive_mixed_with_other_material`, `test_check_reports_part_without_col`, `test_check_reports_unknown_material`, `test_uv_box_density` (1 m cube face spans 2 UV units).
- [ ] **Step 2:** Run `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python tools/blender/tests/run_tests.py` → FAIL (module missing).
- [ ] **Step 3:** Implement `kit` and `run.sh`; `check` reads `props.json` and `materials.json`.
- [ ] **Step 4:** Run tests → all PASS.
- [ ] **Step 5:** Implement `bake.py`; run `Blender -b --python tools/blender/kit/bake.py`; look at each albedo PNG (Read tool) for visible seams, repetition and the "generic procedural noise" anti-goal; re-tune until each reads as its material at 1024² tiled 2×2.
- [ ] **Step 6:** Run `tools/unity.sh run Workshop.EditorTools.MaterialKit.Apply` → OK; commit `feat(art-tools): Blender kit, baked material textures, prop runner`.

### Task 4: Unity model import, prefab builder, highlight and shadows

**Files:**
- Create: `Assets/Game/Scripts/Editor/ModelImport.cs` (AssetPostprocessor for `Assets/Game/Art/Models/`)
- Create: `Assets/Game/Scripts/Editor/PropModels.cs`
- Create: `tools/blender/props/_fixture.py` → `Assets/Game/Tests/Fixtures/fixture_prop.fbx` (two parts, one `bulb` object, `COL_*` boxes)
- Modify: `Assets/Game/Scripts/Runtime/Interaction/Highlight.cs`
- Modify: `Assets/Game/Scripts/Editor/RoomBuilder.cs:237-239` (resize hand colliders only when the part has no model `COL` boxes, i.e. placeholder art)
- Test: `Assets/Game/Tests/EditMode/PropModelsTests.cs`, `Assets/Game/Tests/PlayMode/InteractionTests.cs`

**Interfaces:**
- Consumes: `MaterialKit.Apply/CastsShadows` (Task 2), kit `export` (Task 3).
- Produces: `PropModels.Build()` (batch: every FBX in `Art/Models`) and `PropModels.Build(string modelPath, string prefabPath) -> GameObject`. Rules: `note.fbx` → `note1..note4.prefab`; `room_shell.fbx` → `Art/Room/room_shell.prefab`; others → `Art/Props/<id>.prefab`; no placeholder label; `COL_*` → BoxCollider on the parent transform (centre/size from the box mesh) and the COL object removed; renderers whose material `CastsShadows == false` get `ShadowCastingMode.Off`.
- Produces: `Highlight.Set(bool)` handles each material index separately (`Renderer.SetPropertyBlock(block, index)`).

- [ ] **Step 1:** Write `PropModelsTests`: `Build_ConvertsColBoxesToBoxColliders_AndDropsTheirMeshes`, `Build_TurnsOffShadows_ForNoShadowMaterials`, `Build_RemapsSlotsToKitMaterials` (every renderer material is an asset under `Art/Materials`), `Build_HasNoPlaceholderLabel`, `Build_NoteModel_MakesFourNotePrefabs`; PlayMode `Highlight_MultiMaterialRenderer_KeepsEachSlotsEmission` (renderer with walnut + bulb materials: after `Set(true)` then `Set(false)`, slot 1 emission equals the bulb material's emission).
- [ ] **Step 2:** Build the fixture: `tools/blender/run.sh _fixture build export` (export path overridden to `Assets/Game/Tests/Fixtures/`); run both test sets → FAIL.
- [ ] **Step 3:** Implement `ModelImport` (globalScale 1, `materialImportMode = ImportStandard`, `OnAssignMaterialModel` returns `Art/Materials/<name>.mat` and logs an error for a name missing from the kit, no animation/cameras/lights, readable off), `PropModels`, the `Highlight` change and the `RoomBuilder` hand-collider condition.
- [ ] **Step 4:** Run `tools/unity.sh test EditMode` and `tools/unity.sh test PlayMode` → all PASS (64+new, 70+new, 1 skipped).
- [ ] **Step 5:** Commit `feat(art-tools): import Blender props as prefabs with their own colliders`.

### Task 5: Music box through the whole pipeline (reference asset)

**Files:**
- Create: `tools/blender/props/music_box.py` (port of `tools/blender/music_box.py`, which is then deleted)
- Create: `Assets/Game/Art/Models/music_box.fbx`
- Create: `Assets/Game/Tests/EditMode/PropContractTests.cs`
- Modify: `Assets/Game/Art/README.md` (new "Blender로 다시 만들기" section: `tools/blender/run.sh <id> build check export render`, then `PropModels.Build`, then `RoomBuilder.Build`)

**Interfaces:**
- Consumes: kit (Task 3), `PropModels` (Task 4), `props.json` (Task 1).
- Produces: `PropContractTests` — `[TestCaseSource]` over every non-placeholder prefab in `Art/Props` + `Art/Room`: `HasEveryReadmePart`, `EveryClickablePartHasItsOwnCollider`, `SizeWithinTenPercentOfSpec`, `TrianglesWithinBudget`, `EveryMaterialIsAKitMaterial`. The README part table is encoded once in `PropContractTests.Parts` (id → part names).

- [ ] **Step 1:** Write `PropContractTests` (with only placeholders present the source is empty → run passes vacuously; add `MusicBox_IsModelArt` asserting `music_box.prefab` has no placeholder label).
- [ ] **Step 2:** Run → `MusicBox_IsModelArt` FAILS.
- [ ] **Step 3:** Port the music box: kit materials (`walnut`, `dark_walnut`, `ebony`, `brass`, `felt`, `clear_glass`), lid symbols as `kit.decal` with `symbol_star/circle/triangle/square` in Lamp0..Lamp3 order (★ ● ▲ ■, left to right), `Crank` and `Cylinder` parts, `COL_` boxes for the body and each lamp; `tools/blender/run.sh music_box build check export render` → check empty; review previews.
- [ ] **Step 4:** `tools/unity.sh run Workshop.EditorTools.PropModels.Build`, `tools/unity.sh run Workshop.EditorTools.RoomBuilder.Build`, then both suites → all PASS; `tools/unity.sh run Workshop.EditorTools.ViewCapture.CaptureAll` with `WORKSHOP_CAPTURE_SIZE=1920x1080`, `1920x1200`, `2560x1080`; read the desk close-up captures: lid symbols legible, lamp glow visible during the tune capture, crank reachable.
- [ ] **Step 5:** Commit `feat(art): music box built in Blender` (includes model, script, README, tests).

### Tasks 6–8: Modeling lanes A, B, C (parallel agents, Blender only)

Each lane agent works only in `tools/blender/props/` and `Assets/Game/Art/Models/` for its own ids, never runs Unity or git, and hands back: per id the script, a clean `check`, the preview paths, and one line per spec failure criterion it looked for. Reference: `tools/blender/props/music_box.py` for style and kit use; `props.json` for sizes, parts, anchors and lights; `Assets/Game/Art/README.md` for part pivots and clues.

- **Task 6 (lane A):** `room_shell` (floor planks, wallpaper over panelled wainscot, skirting, cornice, window recess at the `window` anchor, doorway at the `door` anchor), `door` (`Door` hinge pivot left), `bookshelf` (`Book_sun/wave/tree/moon` with `emblem_*` decals and `book_*` colours, filler books, `Panel`, open compartment at the `small_key` anchor), `coat`, `gear_jar`.
- **Task 7 (lane B):** `wall_clock` (`HourHand`, `MinuteHand` pivot at dial centre pointing +Y, `PendulumDoor` left hinge, `clock_face.png` dial, open case at the `crank` anchor, generous `COL_` boxes on hands), `painting` (`Canvas` with `painting.png`, `Lens` with `painting_lens.png`), `window` (`dawn_glow` pane as its own object), `sconce`, `lantern`, `desk_lamp` (bulb separate, light anchor clear), `workbench` (`Drawer` open-top, 0.32 m travel clear, top at the anchors' height).
- **Task 8 (lane C):** `safe` (`Door`, `Dial0..Dial3` rotating on local X with face k showing the k-th symbol of ★ ● ▲ ■ via `symbol_engraved_*`, `Handle`, open interior at the `door_key`/`note4` anchors), `pocket_watch`, `magnifier`, `crank`, `small_key`, `door_key`, `note`.

Steps per id (each lane):
- [ ] **Step 1:** Write `tools/blender/props/<id>.py` using the kit.
- [ ] **Step 2:** Run `tools/blender/run.sh <id> build check export render` → check prints nothing, exit 0.
- [ ] **Step 3:** Read the previews; fix anything matching the spec §2 failure criteria (style mismatch with the music box, visible procedural noise, floating/intersecting parts, over-rounded edges, illegible clue).
- [ ] **Step 4:** Hand back (no commit).

### Task 9: Integrate each lane (coordinator)

**Files:**
- Modify: whatever framing/lighting values in `RoomBuilder.cs` the captures show need it (camera poses, light intensities only)
- Create: `Assets/Game/Tests/PlayMode/ViewTests.cs` → add `EveryInteractable_IsHittableFromItsView`
- Generated: `Art/Props/*.prefab`, `Art/Room/room_shell.prefab`, `Art/Icons/*.png`, `Art/Title/title_bg.png`

- [ ] **Step 1 (once, before the first lane):** Write `EveryInteractable_IsHittableFromItsView` (for each Interactable in the room, some view whose camera sees it returns it from `InteractionController.TargetAt(screenPoint, viewId)` at one of its collider's sample points; use the playthrough helper `SamplePoints`); run → PASS on placeholders.
- [ ] **Step 2 (per lane):** `PropModels.Build` → `RoomBuilder.Build` → EditMode + PlayMode suites → all PASS (fix the model via the lane script, not by loosening tests).
- [ ] **Step 3 (per lane):** Capture all views at 1920×1080, 1920×1200, 2560×1080; check against the spec §2 criteria and the clue list; adjust camera/light values only where needed; re-run suites.
- [ ] **Step 4 (per lane):** Commit `feat(art): <lane> props built in Blender`.
- [ ] **Step 5 (after the last lane):** `tools/unity.sh run Workshop.EditorTools.Pipeline.BuildAll`, suites, `tools/unity.sh build win` → smoke OK; commit `chore(art): regenerate icons and title from the new art`.

### Task 10: Sound candidates with soundbox (parallel agent)

**Files:**
- Create: `tools/sfx/soundbox_pass.py`, `tools/sfx/tests/test_soundbox_pass.py`
- External: soundbox at `~/Documents/project/tools/soundbox` (not in the repo)
- Output (git-ignored): `tools/sfx/out/candidates/<sound>/<label>.wav`, `tools/sfx/out/reel_candidates.wav`, `tools/sfx/out/reel_candidates.txt`, `tools/sfx/out/picks.json`

**Interfaces:**
- Consumes: `foley.master(name, x)`, `foley.loudness(x)`, `foley.write(path, x)`, `foley.reel(files, gap, ambience_excerpt)`, `foley.MASTER`.
- Produces: `soundbox_pass.py generate|screen|master|reel` subcommands; `picks.json` = `{ "<sound>": { "pick": "<label>", "candidates": { "<label>": { "source": "current|foley|stable-audio-3-sfx|midashenglm-gen", "prompt": str|null, "seed": int|null, "lufs": f, "peak_dbtp": f } } } }`; labels are `A`(current), `B`(foley), `C`, `D`(soundbox, best per model).

- [ ] **Step 1:** Install soundbox from source (`git clone`, `npm install`, `npx tsx server/src/cli.ts model install audiocpp`), pull Stable Audio 3.0 SFX and MiDashengLM-Gen; render one 1 s test sound with each.
- [ ] **Step 2:** Write `test_soundbox_pass.py`: `test_screen_rejects_silence_and_clipping` (synthetic arrays), `test_masters_hit_targets` (each mastered candidate within ±1 LU of `MASTER[name]["lufs"]`, peak ≤ −3 dBTP), `test_ambience_loops_without_click` (|first−last sample| small after crossfade); run `tools/.venv/bin/python -m pytest tools/sfx/tests` → FAIL.
- [ ] **Step 3:** Implement `soundbox_pass.py`: prompts table (material, action, space, length from `foley.py`), 3 takes per model per sound, screen (silence, clipping, length, onset > 50 ms, noise ratio), keep best per model, master, reel with spoken-free 1 s gaps and the `reel_candidates.txt` index (sound → A/B/C/D); music box: A (current) vs B (foley).
- [ ] **Step 4:** Run tests → PASS; run the pass; hand back the reel paths and default picks. **Stop: the user listens and picks.**

### Task 11: Ship the picked sounds (after the user's picks)

**Files:**
- Modify: `Assets/Game/Audio/*.wav`; Create: `Assets/Game/Audio/CREDITS.md`
- Test: `Assets/Game/Tests/EditMode/AudioLibraryTests.cs` → add `Credits_ListEveryShippedSound`

- [ ] **Step 1:** Write `Credits_ListEveryShippedSound` (every `Sfx` file name, `music_box`, `ambience` has a CREDITS line with model and licence); run → FAIL.
- [ ] **Step 2:** Copy picks, write CREDITS.md from `picks.json`, `tools/unity.sh run Workshop.EditorTools.AudioBuilder.Build`.
- [ ] **Step 3:** EditMode + PlayMode suites → PASS; commit `feat(audio): sounds picked from soundbox, foley and current takes`.

### Task 12: Final review

- [ ] **Step 1:** Fresh reviewer (most capable model) gets the spec, this plan, the diff since `a260221`, and every capture from Task 9; checks the spec §2 failure criteria and the Review Focus list.
- [ ] **Step 2:** Fix Critical/Important findings test-first; suites green; `tools/unity.sh build win` → smoke OK; commit.
