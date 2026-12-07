using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Events;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Workshop.Content;
using Workshop.Interaction;
using Workshop.Puzzles;
using Workshop.Audio;
using Workshop.UI;
using UnityEngine.UIElements;
using Workshop.View;
using static Workshop.EditorTools.ArtKit;

namespace Workshop.EditorTools
{
    /// <summary>
    /// Generates the room 01 scene: art (replaceable prefabs), lighting, camera views, and puzzle wiring.
    /// Nothing in the scene is edited by hand; change this file and run it again.
    /// </summary>
    public static class RoomBuilder
    {
        public const string DefaultArtRoot = "Assets/Game/Art";
        public const string DefaultScenePath = "Assets/Game/Scenes/Room01.unity";

        public readonly struct Options
        {
            public Options(string artRoot, string scenePath, bool rebuildPlaceholders = false)
            {
                ArtRoot = artRoot;
                ScenePath = scenePath;
                RebuildPlaceholders = rebuildPlaceholders;
            }

            public string ArtRoot { get; }
            public string ScenePath { get; }
            public bool RebuildPlaceholders { get; }
        }

        /// <summary>Batch entry point. Set WORKSHOP_REBUILD_ART=1 to regenerate placeholder art (never replaced art).</summary>
        public static void Build() =>
            Build(new Options(DefaultArtRoot, DefaultScenePath,
                Environment.GetEnvironmentVariable("WORKSHOP_REBUILD_ART") == "1"));

        public static void Build(Options options)
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var builder = new Builder(new ArtKit(options.ArtRoot, options.RebuildPlaceholders));
            builder.Run();
            // RoomArt's placeholder materials share their names with the kit and rebuildPlaceholders rewrites them;
            // the table always wins, so it runs after every material the build made.
            MaterialKit.Apply(MaterialKit.TablePath, MaterialKit.DefaultKitDir, $"{options.ArtRoot}/Materials");

            Directory.CreateDirectory(Path.GetDirectoryName(options.ScenePath));
            // Last, so it reflects the room as built, materials included.
            BakeReflection(options.ScenePath);
            EditorSceneManager.SaveScene(scene, options.ScenePath);
            AssetDatabase.SaveAssets();
            Debug.Log($"[Room] Built {options.ScenePath}");
        }

        /// <summary>The cubemap the room's reflection probe is baked into, next to the scene.</summary>
        public static string ReflectionPath(string scenePath) =>
            $"{Path.GetDirectoryName(scenePath)}/{Path.GetFileNameWithoutExtension(scenePath)}_Reflection.exr".Replace('\\', '/');

        /// <summary>Renders the room's reflection probe into its cubemap asset and assigns it. A Custom probe holds its
        /// cubemap itself; a Baked one takes it from the scene's lighting data, which only a full GI bake writes.</summary>
        static void BakeReflection(string scenePath)
        {
            var probe = UnityEngine.Object.FindFirstObjectByType<ReflectionProbe>();
            string path = ReflectionPath(scenePath);
            // Twice: in a fresh editor the first face rendered (+X) comes out wrong (no green, a fifth of its light),
            // the same first-render state ViewCapture discards a frame for.
            for (int pass = 0; pass < 2; pass++)
                if (!Lightmapping.BakeReflectionProbe(probe, path))
                    throw new InvalidOperationException($"[Room] could not bake the reflection probe to {path}");
            probe.customBakedTexture = AssetDatabase.LoadAssetAtPath<Texture>(path);
        }

        sealed class Builder
        {
            readonly ArtKit kit;
            readonly RoomArt art;
            Transform props, views, lights;
            Transform north, east, south, west;

            public Builder(ArtKit kit)
            {
                this.kit = kit;
                art = new RoomArt(kit);
            }

            public void Run()
            {
                Environment();
                props = Root("Props");
                views = Root("Views");
                lights = Root("Lights");
                kit.Art("Room", "room_shell", Root("Room"), art.Shell);
                north = Frame("North", new Vector3(0, 0, 2.95f), 0);
                east = Frame("East", new Vector3(2.95f, 0, 0), 90);
                south = Frame("South", new Vector3(0, 0, -2.95f), 180);
                west = Frame("West", new Vector3(-2.95f, 0, 0), 270);

                NorthWall();
                EastWall();
                SouthWall();
                WestWall();
                Lighting();
                Views();
                Systems();
            }

            // ---------- setup ----------

            static void Environment()
            {
                RenderSettings.skybox = null;
                RenderSettings.ambientMode = AmbientMode.Flat;
                RenderSettings.ambientLight = new Color(0.17f, 0.15f, 0.13f);
                RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom;
                RenderSettings.fog = false;
            }

            static Transform Root(string name) => new GameObject(name).transform;

            Transform Frame(string name, Vector3 position, float yaw)
            {
                var frame = Empty(props, name, position, new Vector3(0, yaw, 0)).transform;
                return frame;
            }

            /// <summary>A prop: a logic root at a pose in its wall frame, with the replaceable art as its child.</summary>
            GameObject Prop(Transform parent, string id, Vector3 position, Action<Transform> placeholder,
                Vector3 euler = default)
            {
                var root = Empty(parent, id, position, euler);
                kit.Art("Props", id, root.transform, placeholder);
                return root;
            }

            static GameObject ArtOf(GameObject prop) => prop.transform.GetChild(0).gameObject;

            static T Add<T>(GameObject go, string descriptionKey = null) where T : Interactable
            {
                var interactable = go.AddComponent<T>();
                if (descriptionKey != null)
                    interactable.description = ContentBuilder.Text(descriptionKey);
                go.AddComponent<Highlight>();
                return interactable;
            }

            /// <summary>A click volume around a prop that moves the camera to its close-up.</summary>
            static Examinable Region(GameObject prop, string zoomView, string descriptionKey,
                string changedWhen = null, string changedKey = null)
            {
                var region = Empty(prop.transform, "ZoomRegion", Vector3.zero);
                var bounds = LocalBounds(prop.transform, ArtOf(prop));
                bounds.SetMinMax(bounds.min - new Vector3(0.03f, 0.03f, 0.06f), bounds.max + new Vector3(0.03f, 0.03f, 0f));
                FitBox(region, bounds);
                var examinable = region.AddComponent<Examinable>();
                examinable.zoomView = zoomView;
                examinable.description = ContentBuilder.Text(descriptionKey);
                if (changedWhen != null)
                {
                    examinable.changedWhen = changedWhen;
                    examinable.changedDescription = ContentBuilder.Text(changedKey);
                }
                region.AddComponent<Highlight>().source = ArtOf(prop);
                return examinable;
            }

            GameObject PickupProp(Transform parent, string itemId, Vector3 position, Action<Transform> placeholder,
                Vector3 euler = default)
            {
                var prop = Prop(parent, itemId, position, placeholder, euler);
                var pickup = Add<Pickup>(prop);
                pickup.item = Item(itemId);
                pickup.description = pickup.item.IsNote ? pickup.item.displayName : pickup.item.description;
                return prop;
            }

            /// <summary>Hides <paramref name="target"/> until <paramref name="flag"/> is set; a pickup stays gone once taken.</summary>
            static void Reveal(GameObject owner, string flag, GameObject target, string pickedItem = null)
            {
                var visibility = owner.AddComponent<FlagVisibility>();
                visibility.showWhen = flag;
                visibility.hideWhen = pickedItem != null ? Pickup.GotFlag(pickedItem) : null;
                visibility.targets = new[] { target };
                target.SetActive(false);
            }

            static void Motion(GameObject owner, Transform part, string flag, Vector3 offset, Vector3 euler)
            {
                if (part == null) return;
                var motion = owner.AddComponent<FlagMotion>();
                motion.flag = flag;
                motion.target = part;
                motion.openOffset = offset;
                motion.openEuler = euler;
            }

            static void Sound(GameObject owner, string flag, Sfx sound)
            {
                var flagSound = owner.AddComponent<FlagSound>();
                flagSound.flag = flag;
                flagSound.sound = sound;
            }

            static PuzzleDef Puzzle(string id) =>
                AssetDatabase.LoadAssetAtPath<PuzzleDef>($"{ContentBuilder.Folder}/Puzzles/{id}.asset");

            static ItemDef Item(string id) =>
                AssetDatabase.LoadAssetAtPath<ItemDef>($"{ContentBuilder.Folder}/Items/{id}.asset");

            // ---------- walls ----------

            void NorthWall()
            {
                var door = Prop(north, "door", new Vector3(-1.3f, 0, 0), art.Door);
                var lockTarget = Add<ItemUseTarget>(door, "obj.door");
                lockTarget.requiredItem = "door_key";
                lockTarget.successFlag = "door_open";
                lockTarget.lockedText = ContentBuilder.Text("obj.door");
                lockTarget.successText = ContentBuilder.Text("obj.door_open");
                Motion(door, Part(ArtOf(door), "Door"), "door_open", Vector3.zero, new Vector3(0, 100, 0));
                Sound(door, "door_open", Sfx.DoorOpen);

                var clock = Prop(north, "wall_clock", new Vector3(1.3f, 0, 0), art.WallClock);
                Region(clock, "zoom_clock", "obj.clock", "p4_clock", "obj.clock_solved");
                var dial = clock.AddComponent<DialPuzzle>();
                dial.puzzle = Puzzle("p4");
                dial.solvedText = ContentBuilder.Text("obj.clock_solved");
                dial.hourHand = Part(ArtOf(clock), "HourHand");
                dial.minuteHand = Part(ArtOf(clock), "MinuteHand");
                bool placeholderHands = IsPlaceholder(ArtOf(clock));
                Hand(dial, dial.hourHand, true, placeholderHands);
                Hand(dial, dial.minuteHand, false, placeholderHands);
                // Pose the hands at the stopped time so the scene reads correctly before play.
                if (dial.hourHand != null) dial.hourHand.localRotation = Quaternion.Euler(0, 0, -(dial.startHour + dial.startMinute / 60f) * 30f);
                if (dial.minuteHand != null) dial.minuteHand.localRotation = Quaternion.Euler(0, 0, -dial.startMinute * 6f);
                Motion(clock, Part(ArtOf(clock), "PendulumDoor"), "p4_clock", Vector3.zero, new Vector3(0, 105, 0));
                Sound(clock, "p4_clock", Sfx.Solve);
                var crank = PickupProp(clock.transform, "crank", new Vector3(0.06f, 1.08f, -0.14f), art.Crank, new Vector3(0, 0, 90));
                Reveal(clock, "p4_clock", crank, "crank");

                Add<Examinable>(Prop(north, "coat", new Vector3(2.3f, 0, 0), art.Coat), "obj.coat");
                Prop(north, "sconce", new Vector3(0f, 1.95f, 0), art.Sconce);
            }

            static void Hand(DialPuzzle dial, Transform hand, bool isHour, bool placeholder)
            {
                if (hand == null) return;
                var dialHand = Add<DialHand>(hand.gameObject, "obj.clock_solved");
                dialHand.owner = dial;
                dialHand.isHourHand = isHour;
                // The Sconce grazes the dial from 1.3 m to its left, where a shadow-map texel smears across centimetres:
                // the hands' shadow came out stair-stepped over the 7:40 clue. (The dial itself takes no shadows:
                // clock_face's receive_shadows_off in materials.json.)
                foreach (var blade in hand.GetComponentsInChildren<Renderer>(true))
                    blade.shadowCastingMode = ShadowCastingMode.Off;
                // Placeholder blades are thin primitives whose unit boxes are hard to hit; widen them (in the
                // blade's scale) without changing the look. Model hands bring generous COL_ boxes of their own.
                if (placeholder)
                    foreach (var box in hand.GetComponentsInChildren<BoxCollider>())
                        box.size = new Vector3(isHour ? 2.5f : 3.5f, 1.1f, 2f);
            }

            void EastWall()
            {
                var shelf = Prop(east, "bookshelf", Vector3.zero, art.Bookshelf);
                Region(shelf, "zoom_shelf", "obj.bookshelf");
                var sequence = shelf.AddComponent<SequencePuzzle>();
                sequence.puzzle = Puzzle("p1");
                sequence.answer = new[] { "book_sun", "book_wave", "book_tree", "book_moon" };
                sequence.wrongText = ContentBuilder.Text("obj.books_wrong");
                sequence.solvedText = ContentBuilder.Text("obj.books_solved");
                foreach (string kind in RoomArt.BookOrderOnShelf)
                {
                    var book = Part(ArtOf(shelf), "Book_" + kind);
                    if (book == null) continue;
                    var button = Add<SequenceButton>(book.gameObject, "obj.book_" + kind);
                    button.id = "book_" + kind;
                    button.owner = sequence;
                }
                Motion(shelf, Part(ArtOf(shelf), "Panel"), "p1_books", new Vector3(0, 0, 0.3f), Vector3.zero);
                Sound(shelf, "p1_books", Sfx.Solve);
                var key = PickupProp(shelf.transform, "small_key", new Vector3(0.47f, 0.11f, -0.2f), art.SmallKey, new Vector3(0, 30, 0));
                Reveal(shelf, "p1_books", key, "small_key");

                Add<Examinable>(Prop(shelf.transform, "gear_jar", new Vector3(0.74f, 1.465f, -0.2f), art.GearJar), "obj.gear_jar");
            }

            void SouthWall()
            {
                var bench = Prop(south, "workbench", Vector3.zero, art.Workbench);
                Region(bench, "zoom_desk", "obj.desk");

                var drawer = Part(ArtOf(bench), "Drawer");
                if (drawer != null)
                {
                    var lockTarget = Add<ItemUseTarget>(drawer.gameObject, "obj.drawer_locked");
                    lockTarget.requiredItem = "small_key";
                    lockTarget.successFlag = "p2_drawer";
                    lockTarget.lockedText = ContentBuilder.Text("obj.drawer_locked");
                    lockTarget.successText = ContentBuilder.Text("obj.drawer_open");
                    Motion(bench, drawer, "p2_drawer", new Vector3(0, 0, -0.32f), Vector3.zero);
                    Sound(bench, "p2_drawer", Sfx.DrawerOpen);
                    var magnifier = PickupProp(drawer, "magnifier", new Vector3(-0.12f, -0.055f, -0.02f), art.Magnifier, new Vector3(0, -20, 0));
                    var note2 = PickupProp(drawer, "note2", new Vector3(0.14f, -0.055f, 0.06f), art.Note, new Vector3(0, 12, 0));
                    Reveal(bench, "p2_drawer", magnifier, "magnifier");
                    Reveal(bench, "p2_drawer", note2, "note2");
                }

                Add<Examinable>(Prop(bench.transform, "pocket_watch", new Vector3(-0.28f, 0.93f, -0.42f), art.PocketWatch, new Vector3(0, 20, 0)), "obj.desk");

                // Turned so the shade faces the work area (pocket watch, music box, note3) from the bench's left end.
                var lamp = Prop(bench.transform, "desk_lamp", new Vector3(-0.74f, 0.93f, -0.2f), art.DeskLamp, new Vector3(0, -70, 0));
                Add<Examinable>(lamp, "obj.lamp");
                // Out of the shade, along its axis: desk_lamp.py points it 35° forward of straight down (AIM). The wide
                // reflector shade passes a broad cone, which reaches the music box at the far side of the pool.
                var lampLight = Spot("DeskLamp", lamp.transform, new Vector3(0, 0.4f, -0.26f), new Color(1f, 0.7f, 0.42f), 4f, 3.2f, 100f);
                float aim = 35f * Mathf.Deg2Rad;
                lampLight.transform.localRotation = Quaternion.LookRotation(new Vector3(0, -Mathf.Cos(aim), -Mathf.Sin(aim)));

                var box = Prop(bench.transform, "music_box", new Vector3(0.12f, 0.93f, -0.42f), art.MusicBox, new Vector3(0, -8, 0));
                var music = Add<ItemUseTarget>(box, "obj.musicbox");
                music.requiredItem = "crank";
                music.successFlag = "p5_musicbox";
                music.successSound = Sfx.DialTurn;
                music.repeatOnClick = true;
                music.lockedText = ContentBuilder.Text("obj.musicbox");
                music.successText = ContentBuilder.Text("obj.musicbox_play");
                var display = box.AddComponent<MusicBoxDisplay>();
                display.symbolLamps = Enumerable.Range(0, 4)
                    .Select(i => SymbolDecal(Part(ArtOf(box), "Lamp" + i))).ToArray();
                UnityEventTools.AddPersistentListener(music.onSuccess, display.Play);
                var insertedCrank = Part(ArtOf(box), "Crank");
                if (insertedCrank != null)
                    Reveal(box, "p5_musicbox", insertedCrank.gameObject);
                var note3 = PickupProp(bench.transform, "note3", new Vector3(0.36f, 0.93f, -0.32f), art.Note, new Vector3(0, -18, 0));
                Reveal(box, "p5_musicbox", note3, "note3");

                PickupProp(south, "note1", new Vector3(-0.8f, 0f, -1.15f), art.Note, new Vector3(0, 28, 0));
            }

            /// <summary>The renderer showing a lamp's symbol (a symbol_* material): the part itself on placeholder art,
            /// its decal mesh on model art, where parts are empties holding meshes. Only the decal takes the glow and
            /// is kept out of the hover highlight.</summary>
            static Renderer SymbolDecal(Transform lamp) =>
                lamp == null ? null : lamp.GetComponentsInChildren<Renderer>(true)
                    .FirstOrDefault(r => r.sharedMaterials.Any(m => m != null && m.name.StartsWith("symbol_")));

            void WestWall()
            {
                var painting = Prop(west, "painting", new Vector3(-1.3f, 1.65f, 0), art.Painting);
                Region(painting, "zoom_painting", "obj.painting", "p3_painting", "obj.painting_read");
                var canvas = Part(ArtOf(painting), "Canvas");
                if (canvas != null)
                {
                    var target = Add<ItemUseTarget>(canvas.gameObject, "obj.painting");
                    target.requiredItem = "magnifier";
                    target.successFlag = "p3_painting";
                    target.successSound = Sfx.Examine;
                    Sound(painting, "p3_painting", Sfx.Solve);
                    target.lockedText = ContentBuilder.Text("obj.painting");
                    target.successText = ContentBuilder.Text("obj.painting_read");
                }
                var lens = Part(ArtOf(painting), "Lens");
                if (lens != null)
                    Reveal(painting, "p3_painting", lens.gameObject);

                var safe = Prop(west, "safe", new Vector3(0.3f, 0, 0), art.Safe);
                Region(safe, "zoom_safe", "obj.safe");
                var codeLock = safe.AddComponent<CodeLockPuzzle>();
                codeLock.puzzle = Puzzle("p6");
                codeLock.wrongText = ContentBuilder.Text("obj.safe_wrong");
                codeLock.solvedText = ContentBuilder.Text("obj.safe_open");
                codeLock.dials = Enumerable.Range(0, 4).Select(i =>
                {
                    var part = Part(ArtOf(safe), "Dial" + i);
                    if (part == null) return null;
                    var dial = Add<CodeDial>(part.gameObject, "obj.safe");
                    dial.owner = codeLock;
                    dial.index = i;
                    return dial;
                }).Where(d => d != null).ToArray();
                var handle = Part(ArtOf(safe), "Handle");
                if (handle != null)
                    Add<CodeHandle>(handle.gameObject, "obj.safe").owner = codeLock;
                Motion(safe, Part(ArtOf(safe), "Door"), "p6_safe", Vector3.zero, new Vector3(0, 105, 0));
                Sound(safe, "p6_safe", Sfx.SafeOpen);
                var doorKey = PickupProp(safe.transform, "door_key", new Vector3(-0.08f, 0.045f, -0.3f), art.DoorKey, new Vector3(0, 35, 0));
                var note4 = PickupProp(safe.transform, "note4", new Vector3(0.12f, 0.042f, -0.24f), art.Note, new Vector3(0, -10, 0));
                Reveal(safe, "p6_safe", doorKey, "door_key");
                Reveal(safe, "p6_safe", note4, "note4");

                var lantern = Prop(west, "lantern", new Vector3(-0.55f, 0, -0.6f), art.Lantern);
                Point("Lantern", lantern.transform, new Vector3(0, 0.14f, 0), new Color(1f, 0.7f, 0.42f), 1.8f, 3f, LightShadows.Soft);

                var window = Prop(west, "window", new Vector3(1.45f, 1.75f, 0), art.Window);
                Add<Examinable>(window, "obj.window");
                // Pale, not saturated: dawn through old glass. It pools on the floor below the window and grazes the safe's
                // right side; the safe's opened door (swung out to the left) stays outside the cone, so its inner face
                // is not washed flat blue.
                var dawn = Spot("Dawn", window.transform, new Vector3(0, 0, -0.15f), new Color(0.8f, 0.86f, 0.97f), 4.5f, 8f, 40f);
                dawn.transform.LookAt(west.TransformPoint(new Vector3(0.8f, 0.1f, -1.0f)));
            }

            // ---------- light ----------

            void Lighting()
            {
                Point("Fill", lights, new Vector3(0, 2.6f, 0), new Color(1f, 0.82f, 0.64f), 2.2f, 10f, LightShadows.None);
                // Placed out from the wall so the paper next to the sconce does not blow out. Its range reaches across the
                // room (6.5 m, not 5), so the far walls and the opened safe's interior keep some of its warm light. At 8 m it
                // also lit the far corners and skirting, which then read cleaner aged than the room had before its aging.
                Point("Sconce", north, new Vector3(0, 1.9f, -0.7f), new Color(1f, 0.72f, 0.45f), 2.2f, 6.5f, LightShadows.Soft);
                // A picture light over the shelf: the books' emblems must be readable from the close-up.
                var shelfLight = Spot("ShelfLamp", east, new Vector3(0, 2.75f, -1.3f), new Color(1f, 0.82f, 0.62f), 3.5f, 6f, 60f);
                shelfLight.transform.LookAt(east.TransformPoint(new Vector3(0, 1.05f, -0.2f)));
                Reflections();
            }

            /// <summary>
            /// One reflection probe (not a light, so within spec §5.4): without it glossy surfaces reflect nothing and URP
            /// glass shows only the lights' highlights. Box-projected over the
            /// interior, walls at ±2.95 m and floor to ceiling 3 m (room_shell.py IN, CEILING), so each reflection sits on
            /// the wall it comes from; captured from the middle of the room at eye height; 128 px, as the room is dim
            /// and the glossiest surfaces are small. Build bakes it once the room is complete (BakeReflection).
            /// </summary>
            static void Reflections()
            {
                var probe = new GameObject("ReflectionProbe").AddComponent<ReflectionProbe>();
                probe.transform.position = new Vector3(0, 1.5f, 0);
                probe.mode = ReflectionProbeMode.Custom;
                probe.renderDynamicObjects = true;      // nothing in the generated room is marked static
                probe.resolution = 128;
                probe.hdr = true;
                probe.boxProjection = true;
                probe.center = Vector3.zero;
                probe.size = new Vector3(5.9f, 3f, 5.9f);
                probe.blendDistance = 0f;
                probe.intensity = 1f;
                probe.clearFlags = ReflectionProbeClearFlags.SolidColor;
                probe.backgroundColor = Color.black;
            }

            static Light Point(string name, Transform parent, Vector3 position, Color color, float intensity, float range,
                LightShadows shadows)
            {
                var light = Empty(parent, name, position).AddComponent<Light>();
                light.type = LightType.Point;
                light.color = color;
                light.intensity = intensity;
                light.range = range;
                light.shadows = shadows;
                return light;
            }

            static Light Spot(string name, Transform parent, Vector3 position, Color color, float intensity, float range,
                float angle)
            {
                var light = Empty(parent, name, position).AddComponent<Light>();
                light.type = LightType.Spot;
                light.color = color;
                light.intensity = intensity;
                light.range = range;
                light.spotAngle = angle;
                light.innerSpotAngle = angle * 0.55f;
                light.shadows = LightShadows.Soft;
                return light;
            }

            // ---------- views ----------

            void Views()
            {
                Wall("wall_n", north, "wall_w", "wall_e");
                Wall("wall_e", east, "wall_n", "wall_s");
                Wall("wall_s", south, "wall_e", "wall_w");
                Wall("wall_w", west, "wall_s", "wall_n");
                // Far enough back for the whole case, cornice to base, and so the dial and, once the clock opens, the crank.
                Zoom("zoom_clock", "wall_n", north, new Vector3(1.3f, 1.63f, -2.0f), 0f, 46f);
                // Pitched so the frame holds the gear jar (clicked from here) above the clue books and the key below them.
                Zoom("zoom_shelf", "wall_e", east, new Vector3(0f, 1.15f, -2.3f), 6f, 46f);
                Zoom("zoom_desk", "wall_s", south, new Vector3(0f, 1.78f, -1.75f), 34f, 50f);
                Zoom("zoom_painting", "wall_w", west, new Vector3(-1.3f, 1.65f, -1.05f), 0f, 45f);
                Zoom("zoom_safe", "wall_w", west, new Vector3(0.3f, 0.72f, -1.55f), 13f, 42f);
            }

            void Wall(string id, Transform frame, string left, string right)
            {
                var view = Pose(id, frame, new Vector3(0, 1.55f, -3.9f), 6f, 50f);
                view.leftId = left;
                view.rightId = right;
            }

            void Zoom(string id, string parent, Transform frame, Vector3 position, float pitch, float fov) =>
                Pose(id, frame, position, pitch, fov).parentId = parent;

            ViewPoint Pose(string id, Transform frame, Vector3 position, float pitch, float fov)
            {
                var go = new GameObject(id);
                go.transform.SetParent(views, false);
                go.transform.SetPositionAndRotation(frame.TransformPoint(position),
                    frame.rotation * Quaternion.Euler(pitch, 0, 0));
                var view = go.AddComponent<ViewPoint>();
                view.id = id;
                view.fov = fov;
                return view;
            }

            // ---------- systems ----------

            void Systems()
            {
                var cameraGo = new GameObject("Main Camera") { tag = "MainCamera" };
                var cam = cameraGo.AddComponent<Camera>();
                cam.clearFlags = CameraClearFlags.SolidColor;
                cam.backgroundColor = Color.black;
                cam.nearClipPlane = 0.03f;
                cam.farClipPlane = 30f;
                cameraGo.AddComponent<AudioListener>();
                var urp = cameraGo.AddComponent<UniversalAdditionalCameraData>();
                urp.renderPostProcessing = true;
                urp.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing;
                urp.antialiasingQuality = AntialiasingQuality.High;

                var volume = new GameObject("Global Volume").AddComponent<Volume>();
                volume.isGlobal = true;
                volume.sharedProfile = RenderSetup.Profile();

                new GameObject("Audio").AddComponent<AudioService>().library = AudioBuilder.Build();
                var session = new GameObject("Session").AddComponent<GameSession>();
                session.Room = AssetDatabase.LoadAssetAtPath<RoomDef>(ContentBuilder.Room01Path);

                var viewController = new GameObject("ViewController").AddComponent<ViewController>();
                viewController.cam = cam;
                var input = viewController.gameObject.AddComponent<InteractionController>();
                input.views = viewController;
                input.hoverCursor = UiAssets.HoverCursor();
                input.hoverHotspot = new Vector2(16, 16);

                var hudObject = new GameObject("HUD");
                var document = hudObject.AddComponent<UIDocument>();
                document.panelSettings = UiAssets.Panel();
                document.visualTreeAsset = UiAssets.Tree(UiAssets.HudPath);
                var hud = hudObject.AddComponent<HudView>();
                hud.views = viewController;
                hud.pauseTree = UiAssets.Tree(UiAssets.PausePath);
                hud.settingsTree = UiAssets.Tree(UiAssets.SettingsPath);
                hudObject.AddComponent<EndingView>().tree = UiAssets.Tree(UiAssets.EndingPath);
            }
        }
    }
}
