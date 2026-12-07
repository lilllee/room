using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using Newtonsoft.Json.Linq;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using Workshop.EditorTools;
using Workshop.Puzzles;

namespace Workshop.Tests
{
    /// <summary>
    /// What every model-art prefab (PropModels.Build from tools/blender) keeps to: the README's moving parts, a
    /// collider of their own on each, its tools/blender/spec/props.json size and triangle budget, and kit materials
    /// only. Placeholder prefabs are left out, so the sources only hold the props already replaced.
    /// </summary>
    public class PropContractTests
    {
        const string ArtRoot = RoomBuilder.DefaultArtRoot;
        const string MusicBox = ArtRoot + "/Props/music_box.prefab";
        const string Safe = ArtRoot + "/Props/safe.prefab";
        const string Door = ArtRoot + "/Props/door.prefab";
        // tools/blender/kit check's limits: outer size within 10 %; on an axis the placeholder made thinner than
        // 3 cm the model may be any thinner and at most max(10 %, 2 mm) thicker.
        const float SizeTolerance = 0.10f;
        const float ThinAxis = 0.03f;
        const float ThinOver = 0.002f;
        const int BudgetSmall = 5000, BudgetLarge = 20000, BudgetRoom = 250000;
        const string RoomShell = "room_shell";

        /// <summary>The moving parts the game drives, by prefab (Assets/Game/Art/README.md).</summary>
        public static readonly IReadOnlyDictionary<string, string[]> Parts = new Dictionary<string, string[]>
        {
            ["door"] = new[] { "Door" },
            ["wall_clock"] = new[] { "HourHand", "MinuteHand", "PendulumDoor" },
            ["bookshelf"] = new[] { "Book_sun", "Book_wave", "Book_tree", "Book_moon", "Panel" },
            ["workbench"] = new[] { "Drawer" },
            ["music_box"] = new[] { "Lamp0", "Lamp1", "Lamp2", "Lamp3", "Crank" },
            ["painting"] = new[] { "Canvas", "Lens" },
            ["safe"] = new[] { "Door", "Dial0", "Dial1", "Dial2", "Dial3", "Handle" },
        };

        /// <summary>The symbol textures in Symbols.All order: ★ ● ▲ ■.</summary>
        static readonly string[] SymbolKinds = { "star", "circle", "triangle", "square" };

        static JObject spec;

        /// <summary>Every prefab in Art/Props and Art/Room without the placeholder label.</summary>
        public static IEnumerable<string> ModelPrefabs() =>
            AssetDatabase.FindAssets("t:Prefab", new[] { ArtRoot + "/Props", ArtRoot + "/Room" })
                .Select(AssetDatabase.GUIDToAssetPath)
                .Where(path => !AssetDatabase.GetLabels(AssetDatabase.LoadAssetAtPath<GameObject>(path))
                    .Contains(ArtKit.PlaceholderLabel))
                .OrderBy(path => path, System.StringComparer.Ordinal);

        static GameObject Load(string path)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            Assert.IsNotNull(prefab, $"no prefab at {path}");
            return prefab;
        }

        static string Id(string path) => Path.GetFileNameWithoutExtension(path);

        static JToken Spec(string path)
        {
            spec ??= JObject.Parse(File.ReadAllText(Path.GetFullPath(Path.Combine(Application.dataPath, "..", PropSpec.SpecPath))));
            var entry = spec[Id(path)];
            Assert.IsNotNull(entry, $"{PropSpec.SpecPath} has no entry '{Id(path)}'");
            return entry;
        }

        static Transform Find(GameObject prefab, string name) =>
            prefab.GetComponentsInChildren<Transform>(true).SingleOrDefault(t => t.name == name);

        /// <summary>The nearest README part at or above <paramref name="t"/>, or null for the body.</summary>
        static Transform OwnerPart(Transform t, ICollection<string> parts)
        {
            for (; t != null; t = t.parent)
                if (parts.Contains(t.name))
                    return t;
            return null;
        }

        /// <summary>The meshes' bounds in the prefab root's frame (mesh boxes, so a turned part errs large).</summary>
        static Bounds MeshBounds(GameObject prefab)
        {
            Bounds? result = null;
            foreach (var filter in prefab.GetComponentsInChildren<MeshFilter>(true).Where(f => f.sharedMesh != null))
            {
                var b = filter.sharedMesh.bounds;
                for (int i = 0; i < 8; i++)
                {
                    var corner = b.center + Vector3.Scale(b.extents,
                        new Vector3((i & 1) == 0 ? -1 : 1, (i & 2) == 0 ? -1 : 1, (i & 4) == 0 ? -1 : 1));
                    var local = prefab.transform.InverseTransformPoint(filter.transform.TransformPoint(corner));
                    if (result is { } acc) { acc.Encapsulate(local); result = acc; }
                    else result = new Bounds(local, Vector3.zero);
                }
            }
            Assert.IsTrue(result.HasValue, $"{prefab.name} has no meshes");
            return result.Value;
        }

        static bool IsSymbol(Material m) => m != null && m.name.StartsWith("symbol_");

        [TestCaseSource(nameof(ModelPrefabs))]
        public void HasEveryReadmePart(string path)
        {
            var prefab = Load(path);
            if (!Parts.TryGetValue(Id(path), out var names))
                return;
            foreach (string name in names)
                Assert.AreEqual(1, prefab.GetComponentsInChildren<Transform>(true).Count(t => t.name == name),
                    $"{Id(path)} needs exactly one part named '{name}' (Assets/Game/Art/README.md)");
        }

        [TestCaseSource(nameof(ModelPrefabs))]
        public void EveryClickablePartHasItsOwnCollider(string path)
        {
            var prefab = Load(path);
            CollectionAssert.IsEmpty(prefab.GetComponentsInChildren<MeshCollider>(true),
                $"{Id(path)}: colliders come only from the model's COL_ boxes");
            if (!Parts.TryGetValue(Id(path), out var names))
                return;
            var boxes = prefab.GetComponentsInChildren<BoxCollider>(true);
            foreach (string name in names)
            {
                var part = Find(prefab, name);
                Assert.IsNotNull(part, $"{Id(path)} has no part '{name}'");
                Assert.IsTrue(boxes.Any(b => OwnerPart(b.transform, names) == part),
                    $"{Id(path)}: part '{name}' has no BoxCollider of its own (a COL_ box under it in Blender)");
            }
        }

        [TestCaseSource(nameof(ModelPrefabs))]
        public void SizeWithinTenPercentOfSpec(string path)
        {
            var size = MeshBounds(Load(path)).size;
            var want = Spec(path)["size"].Select(v => (float)v).ToArray();
            for (int i = 0; i < 3; i++)
            {
                string axis = "XYZ"[i].ToString();
                if (want[i] < ThinAxis)
                {
                    float over = Mathf.Max(SizeTolerance * want[i], ThinOver);
                    Assert.LessOrEqual(size[i], want[i] + over + 1e-4f,
                        $"{Id(path)} {axis}: {size[i]:F4} m on a thin axis (spec {want[i]:F4} m, at most {over * 1000:F1} mm over)");
                }
                else
                    Assert.AreEqual(want[i], size[i], SizeTolerance * want[i] + 1e-4f,
                        $"{Id(path)} {axis}: {size[i]:F4} m vs spec {want[i]:F4} m (limit ±10 %)");
            }
        }

        [TestCaseSource(nameof(ModelPrefabs))]
        public void TrianglesWithinBudget(string path)
        {
            long triangles = Load(path).GetComponentsInChildren<MeshFilter>(true)
                .Where(f => f.sharedMesh != null)
                .Sum(f => Enumerable.Range(0, f.sharedMesh.subMeshCount).Sum(s => (long)f.sharedMesh.GetIndexCount(s) / 3));
            int budget = Id(path) == RoomShell ? BudgetRoom : (bool)Spec(path)["small"] ? BudgetSmall : BudgetLarge;
            Assert.LessOrEqual(triangles, budget, $"{Id(path)}: {triangles} triangles");
        }

        [TestCaseSource(nameof(ModelPrefabs))]
        public void EveryMaterialIsAKitMaterial(string path)
        {
            var table = MaterialKit.Load();
            foreach (var r in Load(path).GetComponentsInChildren<Renderer>(true))
                foreach (var m in r.sharedMaterials)
                {
                    Assert.IsNotNull(m, $"{Id(path)}: '{r.name}' has an empty material slot");
                    Assert.IsTrue(table.ContainsKey(m.name), $"{Id(path)}: '{r.name}' uses '{m.name}', not in materials.json");
                    Assert.AreEqual($"{MaterialKit.DefaultMaterialsDir}/{m.name}.mat", AssetDatabase.GetAssetPath(m),
                        $"{Id(path)}: '{r.name}' must use the kit's {m.name}.mat");
                }
        }

        [TestCaseSource(nameof(ModelPrefabs))]
        public void MeshesAreLowerSnakeCase(string path)
        {
            // Parts are the README's PascalCase empties; a mesh never repeats a part's name in any case
            // (lamp0_symbol under Lamp0, crank_mesh under Crank), so a lookup by name can only find the part.
            var parts = Parts.TryGetValue(Id(path), out var names) ? names : new string[0];
            var bad = Load(path).GetComponentsInChildren<MeshFilter>(true).Select(f => f.name)
                .Where(n => !Regex.IsMatch(n, "^[a-z0-9_]+$") ||
                            parts.Any(p => string.Equals(p, n, System.StringComparison.OrdinalIgnoreCase)))
                .ToArray();
            CollectionAssert.IsEmpty(bad, $"{Id(path)}: meshes are lower_snake_case and never a part's name");
        }

        [Test]
        public void MusicBox_IsModelArt()
        {
            CollectionAssert.DoesNotContain(AssetDatabase.GetLabels(Load(MusicBox)), ArtKit.PlaceholderLabel,
                "music_box.prefab is built from Art/Models/music_box.fbx by PropModels.Build");
        }

        [Test]
        public void MusicBox_LampsShowTheSymbolsLeftToRight()
        {
            var prefab = Load(MusicBox);
            float left = float.NegativeInfinity;
            for (int i = 0; i < SymbolKinds.Length; i++)
            {
                var lamp = Find(prefab, "Lamp" + i);
                Assert.IsNotNull(lamp, $"no Lamp{i}");
                var symbols = lamp.GetComponentsInChildren<Renderer>(true).Where(r => r.sharedMaterials.Any(IsSymbol)).ToArray();
                Assert.AreEqual(1, symbols.Length, $"Lamp{i} carries one symbol decal, which MusicBoxDisplay lights");
                Assert.AreEqual(1, symbols[0].sharedMaterials.Length, $"Lamp{i}'s decal has the symbol material alone");
                Assert.AreEqual("symbol_" + SymbolKinds[i], symbols[0].sharedMaterial.name, $"Lamp{i} shows {SymbolKinds[i]}");
                float x = prefab.transform.InverseTransformPoint(symbols[0].transform.position).x;
                Assert.Greater(x, left, $"Lamp{i} sits right of Lamp{i - 1}");
                left = x;
            }
        }

        /// <summary>
        /// The safe's code reads from the room (spec §2 clue criterion): after CodeDial.Show(k), as the game turns a
        /// drum, the face looking into the room (-Z, toward the zoom_safe camera) is the k-th symbol of ★ ● ▲ ■, upright
        /// and not mirrored. A sign slip in the model or in the dial's turn would show ■ where ● belongs and make the
        /// safe look unsolvable, while the puzzle's logic still passes.
        /// </summary>
        [Test]
        public void Safe_ShowK_TurnsTheKthSymbolUprightToTheRoom()
        {
            var safe = Object.Instantiate(Load(Safe));
            try
            {
                for (int i = 0; i < 4; i++)
                {
                    var part = Find(safe, "Dial" + i);
                    Assert.IsNotNull(part, $"no Dial{i}");
                    var dial = part.gameObject.AddComponent<CodeDial>();
                    var faces = part.GetComponentsInChildren<Renderer>(true)
                        .Where(r => r.sharedMaterials.Any(m => m != null && m.name.StartsWith("symbol_engraved_"))).ToArray();
                    Assert.AreEqual(SymbolKinds.Length, faces.Length, $"Dial{i} has one engraved symbol per face");
                    for (int k = 0; k < SymbolKinds.Length; k++)
                    {
                        dial.Show(k);
                        var toRoom = faces.Where(r => Vector3.Dot(DecalAxes(r, safe.transform).normal, Vector3.back) > 0.99f).ToArray();
                        Assert.AreEqual(1, toRoom.Length, $"Dial{i}.Show({k}): one face looks into the room");
                        var (_, up, right) = DecalAxes(toRoom[0], safe.transform);
                        Assert.AreEqual("symbol_engraved_" + SymbolKinds[k], toRoom[0].sharedMaterial.name,
                            $"Dial{i}.Show({k}) shows {Symbols.All[k]}");
                        Assert.Greater(Vector3.Dot(up, Vector3.up), 0.99f, $"Dial{i}.Show({k}): the symbol stands upright (its up {up})");
                        Assert.Greater(Vector3.Dot(right, Vector3.right), 0.99f, $"Dial{i}.Show({k}): the symbol is not mirrored (its right {right})");
                    }
                }
            }
            finally
            {
                Object.DestroyImmediate(safe);
            }
        }

        /// <summary>A flat decal quad's facing, its texture's up (+V) and right (+U), as directions in <paramref name="frame"/>.</summary>
        static (Vector3 normal, Vector3 up, Vector3 right) DecalAxes(Renderer decal, Transform frame)
        {
            var mesh = decal.GetComponent<MeshFilter>().sharedMesh;
            var vertices = mesh.vertices;
            var uv = mesh.uv;
            Vector3 Mean(int axis, bool high)
            {
                var picked = Enumerable.Range(0, vertices.Length).Where(i => uv[i][axis] > 0.5f == high)
                    .Select(i => frame.InverseTransformPoint(decal.transform.TransformPoint(vertices[i]))).ToArray();
                return picked.Aggregate(Vector3.zero, (sum, v) => sum + v) / picked.Length;
            }
            var normal = frame.InverseTransformDirection(decal.transform.TransformDirection(mesh.normals[0]));
            return (normal.normalized, (Mean(1, true) - Mean(1, false)).normalized, (Mean(0, true) - Mean(0, false)).normalized);
        }

        /// <summary>
        /// The open doorway (the ending, wall_n_door_open) shows daylight that reads as light, not a flat card: the
        /// doorway glow is dawn_doorway, a black surface lit by an emission map (tools/blender/kit/bake.py) that is
        /// brightest at the threshold and fades upward. Mapped once, clamped; it casts no shadow and takes none.
        /// </summary>
        [Test]
        public void Door_DoorwayGlowFadesUpFromTheThreshold()
        {
            var glow = Load(Door).GetComponentsInChildren<Renderer>(true).Single(r => r.name == "doorway_glow");
            Assert.AreEqual(1, glow.sharedMaterials.Length, "the glow is its own object");
            var mat = glow.sharedMaterial;
            Assert.AreEqual("dawn_doorway", mat.name);
            Assert.AreEqual(ShadowCastingMode.Off, glow.shadowCastingMode);
            Assert.IsTrue(mat.IsKeywordEnabled("_RECEIVE_SHADOWS_OFF"), "a shadow on a glow reads as a dark shape on the light");
            Assert.AreEqual(0f, mat.GetColor("_BaseColor").maxColorComponent, "light only: room lights add nothing to it");
            Assert.Greater(mat.GetColor("_EmissionColor").maxColorComponent, 0f);
            var map = mat.GetTexture("_EmissionMap");
            string path = AssetDatabase.GetAssetPath(map);
            Assert.AreEqual("Assets/Game/Art/Textures/kit/dawn_doorway.png", path);
            Assert.AreEqual(TextureWrapMode.Clamp, map.wrapMode, "mapped once: its top and bottom rows must not bleed into each other");

            var png = new Texture2D(2, 2);
            try
            {
                Assert.IsTrue(png.LoadImage(File.ReadAllBytes(path)));
                var px = png.GetPixels();
                float Rows(int from, int to) => Enumerable.Range(from * png.width, (to - from) * png.width)
                    .Average(i => px[i].linear.grayscale);
                int tenth = png.height / 10;
                float threshold = Rows(0, tenth), head = Rows(png.height - tenth, png.height);
                Assert.Greater(threshold, 2f * head, $"the threshold ({threshold:F3}) is brighter than the head ({head:F3})");
            }
            finally
            {
                Object.DestroyImmediate(png);
            }
        }

        static Material[] MaterialsOf(string prefabPath) =>
            Load(prefabPath).GetComponentsInChildren<Renderer>(true).SelectMany(r => r.sharedMaterials).Distinct().ToArray();

        static void AssertBakedMap(Material mat, string name, string owner)
        {
            Assert.IsNotNull(mat, $"{owner} has no {name} material");
            Assert.AreEqual($"Assets/Game/Art/Textures/kit/{name}_albedo.png", AssetDatabase.GetAssetPath(mat.GetTexture("_BaseMap")),
                $"{owner}'s {name} shows its baked map (tools/blender/kit/bake.py)");
        }

        /// <summary>The four notes read as handwritten sheets (faint ink lines), not blank paper: the sheet's top carries
        /// the note material, paper with ink baked onto it.</summary>
        [Test]
        public void Notes_ShowInkOnTheirSheet()
        {
            for (int i = 1; i <= 4; i++)
                AssertBakedMap(MaterialsOf($"{ArtRoot}/Props/note{i}.prefab").FirstOrDefault(m => m.name == "note"), "note", "note" + i);
        }

        /// <summary>obj.gear_jar: the lid reads '수리 대기'. A paper label on the lid shows it.</summary>
        [Test]
        public void GearJar_LidCarriesItsLabel()
        {
            AssertBakedMap(MaterialsOf($"{ArtRoot}/Props/gear_jar.prefab").FirstOrDefault(m => m.name == "jar_label"), "jar_label", "gear_jar");
        }

        /// <summary>The room's old glass is dusty, not clear. The boarded window's panes are dusty_glass: in the wall view the
        /// sconce's highlight on smooth panes bloomed into a warm orb. The gear jar's glass is sooty_glass: in clear glass,
        /// and then in dusty_glass, it vanished at zoom_shelf, leaving its lid over a streak of light.</summary>
        [TestCase("window", "dusty_glass")]
        [TestCase("gear_jar", "sooty_glass")]
        public void OldGlass_IsDusty(string id, string glass)
        {
            var names = MaterialsOf($"{ArtRoot}/Props/{id}.prefab").Select(m => m.name).ToArray();
            Assert.Contains(glass, names);
            Assert.IsFalse(names.Contains("clear_glass"), string.Join(", ", names));
        }

        /// <summary>The gear jar's glass lies under a film of soot and dust that thickens toward the jar's edges, where it is
        /// seen edge-on (materials.json dust_film, shader Workshop/DustyGlass): its walls and outline show at zoom_shelf.</summary>
        [Test]
        public void GearJar_GlassShowsItsDustFilm()
        {
            var glass = MaterialsOf($"{ArtRoot}/Props/gear_jar.prefab").Single(m => m.name == "sooty_glass");
            Assert.AreEqual("Workshop/DustyGlass", glass.shader.name);
        }

        /// <summary>
        /// The room has aged (grime, soot, scuffs, worn paths) and the coat is oil-stained (obj.coat): both carry the aging
        /// decals, which cast no shadow (they lie a millimetre off their surface).
        /// </summary>
        [TestCase(ArtRoot + "/Room/room_shell.prefab")]
        [TestCase(ArtRoot + "/Props/coat.prefab")]
        public void AgedSurfaces_CarryTheAgingDecals(string path)
        {
            var decals = Load(path).GetComponentsInChildren<Renderer>(true)
                .Where(r => r.sharedMaterials.Any(m => m != null && m.name == "aging")).ToArray();
            Assert.IsNotEmpty(decals, $"{path} has no aging decals");
            AssertBakedMap(decals[0].sharedMaterials.First(m => m.name == "aging"), "aging", Id(path));
            foreach (var r in decals)
            {
                Assert.AreEqual(UnityEngine.Rendering.ShadowCastingMode.Off, r.shadowCastingMode, $"{r.name} casts no shadow");
                // Their own renderer: a decal sharing one would switch the shadow of the surface under it off too.
                Assert.IsTrue(r.sharedMaterials.All(m => m != null && m.name == "aging"), $"{r.name} holds only decals");
            }
        }
    }
}
