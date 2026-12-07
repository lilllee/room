using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text.RegularExpressions;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.TestTools;
using Workshop.EditorTools;
using Object = UnityEngine.Object;

namespace Workshop.Tests
{
    /// <summary>
    /// Model import and prefab building, on the Blender fixture from tools/blender/props/_fixture.py (its docstring
    /// lists the parts, materials and COL_ boxes these numbers come from).
    /// </summary>
    public class PropModelsTests
    {
        const string Fixture = "Assets/Game/Tests/Fixtures/fixture_prop.fbx";
        const string Temp = "Assets/Game/Tests/Temp";
        const string ArtRoot = Temp + "/Art";
        const string PrefabPath = ArtRoot + "/Props/fixture_prop.prefab";
        /// <summary>Model copies go inside Fixtures so ModelImport handles them like Art/Models.</summary>
        const string TempModels = "Assets/Game/Tests/Fixtures/Temp";

        [SetUp]
        public void SetUp()
        {
            AssetDatabase.DeleteAsset(Temp);
            AssetDatabase.DeleteAsset(TempModels);
            AssetDatabase.CreateFolder("Assets/Game/Tests", "Temp");
            AssetDatabase.CreateFolder("Assets/Game/Tests/Fixtures", "Temp");
        }

        [TearDown]
        public void TearDown()
        {
            AssetDatabase.DeleteAsset(Temp);
            AssetDatabase.DeleteAsset(TempModels);
        }

        static GameObject Build() => PropModels.Build(Fixture, PrefabPath);

        static Transform Find(GameObject root, string name) =>
            root.GetComponentsInChildren<Transform>(true).Single(t => t.name == name);

        static Renderer RendererOf(GameObject root, string name) => Find(root, name).GetComponent<Renderer>();

        /// <summary>The BoxColliders on <paramref name="owner"/> itself, as (world centre, local size), left to right.</summary>
        static void AssertBoxes(Transform owner, params (Vector3 worldCenter, Vector3 size)[] expected)
        {
            var boxes = owner.GetComponents<BoxCollider>()
                .Select(b => (center: owner.TransformPoint(b.center), b.size))
                .OrderBy(b => b.center.x).ToArray();
            Assert.AreEqual(expected.Length, boxes.Length, $"BoxColliders on {owner.name}");
            for (int i = 0; i < boxes.Length; i++)
            {
                Assert.Less(Vector3.Distance(expected[i].worldCenter, boxes[i].center), 0.001f,
                    $"{owner.name} box {i} centre: expected {expected[i].worldCenter}, got {boxes[i].center}");
                Assert.Less(Vector3.Distance(expected[i].size, boxes[i].size), 0.001f,
                    $"{owner.name} box {i} size: expected {expected[i].size}, got {boxes[i].size}");
            }
        }

        /// <summary>The fixture's parts in the Unity frame: Blender (x, y, z) is Unity (x, z, y), so a Blender
        /// rotation by a degrees about an axis is a Unity rotation by -a about the swapped axis.</summary>
        static readonly Vector3 LidPivot = new(0f, 0.2f, 0f);
        static readonly Vector3 KnobLocalPivot = new(0f, 0.02f, -0.15f);     // in Lid; Blender (0, -0.15, 0.22) world
        static readonly Quaternion KnobRest = Quaternion.Euler(0f, -30f, 0f); // Blender 30 degrees about Z
        static readonly Vector3 LampPivot = new(0.1f, 0.15f, -0.2f);
        static readonly Quaternion LampRest = Quaternion.Euler(-15f, 0f, 0f); // Blender 15 degrees about X: tipped down

        [Test]
        public void Build_ConvertsColBoxesToBoxColliders_AndDropsTheirMeshes()
        {
            var prefab = Build();

            var all = prefab.GetComponentsInChildren<Transform>(true);
            Assert.IsEmpty(all.Where(t => t.name.StartsWith("COL_")).Select(t => t.name), "COL_ objects are removed");
            Assert.IsEmpty(prefab.GetComponentsInChildren<MeshFilter>(true)
                .Where(f => f.sharedMesh == null || f.sharedMesh.name.StartsWith("COL_")).Select(f => f.name),
                "no mesh of a COL_ box is left");
            Assert.IsEmpty(prefab.GetComponentsInChildren<MeshCollider>(true), "colliders come only from COL_ boxes");
            Assert.AreEqual(5, prefab.GetComponentsInChildren<BoxCollider>(true).Length);

            AssertBoxes(prefab.transform,
                (new Vector3(-0.075f, 0.1f, -0.1f), new Vector3(0.15f, 0.2f, 0.2f)),
                (new Vector3(0.075f, 0.1f, -0.1f), new Vector3(0.15f, 0.2f, 0.2f)));
            AssertBoxes(Find(prefab, "Lid"), (new Vector3(0f, 0.21f, -0.1f), new Vector3(0.3f, 0.02f, 0.2f)));
            AssertBoxes(Find(prefab, "Knob"),
                (LidPivot + KnobLocalPivot + new Vector3(0f, 0.006f, 0f), new Vector3(0.024f, 0.012f, 0.024f)));
            AssertBoxes(Find(prefab, "Lamp"),
                (LampPivot + LampRest * new Vector3(0f, 0f, -0.02f), new Vector3(0.04f, 0.04f, 0.04f)));
        }

        static void AssertPart(Transform part, Transform parent, Vector3 localPosition, Quaternion localRotation)
        {
            Assert.AreSame(parent, part.parent, $"{part.name}'s parent");
            Assert.Less(Vector3.Distance(localPosition, part.localPosition), 0.005f,
                $"{part.name} pivot: expected {localPosition}, got {part.localPosition}");
            Assert.Less(Quaternion.Angle(localRotation, part.localRotation), 0.5f,
                $"{part.name} rest rotation: expected {localRotation.eulerAngles}, got {part.localRotation.eulerAngles}");
        }

        [Test]
        public void Build_KeepsEveryPartsPivotAndRestRotation()
        {
            var prefab = Build();

            var lid = Find(prefab, "Lid");
            AssertPart(lid, prefab.transform, LidPivot, Quaternion.identity);
            AssertPart(Find(prefab, "Knob"), lid, KnobLocalPivot, KnobRest);
            AssertPart(Find(prefab, "Lamp"), prefab.transform, LampPivot, LampRest);
        }

        [Test]
        public void Build_NestedPartsBox_SitsAroundItsOwnMesh()
        {
            var prefab = Build();

            var knob = Find(prefab, "Knob");
            var cap = Find(prefab, "knob_cap");
            Assert.AreSame(knob, cap.parent);
            var mesh = cap.GetComponent<MeshFilter>().sharedMesh.bounds;
            var corners = Enumerable.Range(0, 8).Select(i => knob.InverseTransformPoint(cap.TransformPoint(
                mesh.center + Vector3.Scale(mesh.extents, new Vector3(i & 1, (i >> 1) & 1, (i >> 2) & 1) * 2f - Vector3.one))));
            var around = new Bounds(knob.InverseTransformPoint(cap.TransformPoint(mesh.center)), Vector3.zero);
            foreach (var c in corners)
                around.Encapsulate(c);

            Assert.Less(Vector3.Distance(new Vector3(0f, 0.006f, 0f), around.center), 0.001f,
                $"the cap stands on the Knob's pivot; its centre is at {around.center} (Knob frame)");
            var box = knob.GetComponent<BoxCollider>();
            Assert.Less(Vector3.Distance(around.center, box.center), 0.001f,
                $"box centre {box.center} vs the cap's {around.center} (Knob frame)");
            Assert.Less(Vector3.Distance(around.size, box.size), 0.001f,
                $"box size {box.size} vs the cap's {around.size} (Knob frame)");
        }

        [Test]
        public void Build_TurnsOffShadows_ForNoShadowMaterials()
        {
            var prefab = Build();

            Assert.AreEqual(ShadowCastingMode.Off, RendererOf(prefab, "bulb").shadowCastingMode,
                "bulb has shadows false in materials.json: a lamp's light sits inside it");
            Assert.AreEqual(ShadowCastingMode.On, RendererOf(prefab, "body").shadowCastingMode);
            Assert.AreEqual(ShadowCastingMode.On, RendererOf(prefab, "socket").shadowCastingMode);
        }

        [Test]
        public void Build_RemapsSlotsToKitMaterials()
        {
            var prefab = Build();

            var renderers = prefab.GetComponentsInChildren<Renderer>(true);
            Assert.AreEqual(5, renderers.Length, "body, lid board, knob cap, socket and bulb");
            foreach (var r in renderers)
                foreach (var m in r.sharedMaterials)
                {
                    Assert.IsNotNull(m, r.name + " has an empty slot");
                    Assert.AreEqual($"{MaterialKit.DefaultMaterialsDir}/{m.name}.mat", AssetDatabase.GetAssetPath(m),
                        r.name + ": every slot is the kit material asset of the same name");
                }
            CollectionAssert.AreEquivalent(new[] { "walnut", "brass" },
                RendererOf(prefab, "body").sharedMaterials.Select(m => m.name), "both slots of a joined object");
        }

        [Test]
        public void Build_HasNoPlaceholderLabel()
        {
            // The placeholder RoomBuilder generated earlier at the same path.
            var cube = GameObject.CreatePrimitive(PrimitiveType.Cube);
            Directory.CreateDirectory(Path.GetDirectoryName(PrefabPath));
            var old = PrefabUtility.SaveAsPrefabAsset(cube, PrefabPath);
            Object.DestroyImmediate(cube);
            AssetDatabase.SetLabels(old, new[] { ArtKit.PlaceholderLabel });

            var prefab = Build();

            CollectionAssert.DoesNotContain(AssetDatabase.GetLabels(prefab), ArtKit.PlaceholderLabel,
                "RoomBuilder must never regenerate model art");
            Assert.IsNotNull(Find(prefab, "Lid"), "the model replaced the placeholder's content");
        }

        [Test]
        public void Build_NoteModel_MakesFourNotePrefabs()
        {
            Assert.IsTrue(AssetDatabase.CopyAsset(Fixture, TempModels + "/note.fbx"));

            PropModels.BuildAll(TempModels, ArtRoot);

            for (int i = 1; i <= 4; i++)
            {
                var note = AssetDatabase.LoadAssetAtPath<GameObject>($"{ArtRoot}/Props/note{i}.prefab");
                Assert.IsNotNull(note, $"note{i}.prefab");
                CollectionAssert.DoesNotContain(AssetDatabase.GetLabels(note), ArtKit.PlaceholderLabel);
                Assert.IsNotNull(RendererOf(note, "body"), "built from note.fbx");
            }
            Assert.IsFalse(File.Exists(ArtRoot + "/Props/note.prefab"), "the shared model has no prefab of its own");
        }

        [Test]
        public void BuildAll_PutsRoomShellInRoom_AndOtherModelsInProps()
        {
            Assert.IsTrue(AssetDatabase.CopyAsset(Fixture, TempModels + "/room_shell.fbx"));
            Assert.IsTrue(AssetDatabase.CopyAsset(Fixture, TempModels + "/sconce.fbx"));

            PropModels.BuildAll(TempModels, ArtRoot);

            Assert.IsNotNull(AssetDatabase.LoadAssetAtPath<GameObject>(ArtRoot + "/Room/room_shell.prefab"));
            Assert.IsFalse(File.Exists(ArtRoot + "/Props/room_shell.prefab"));
            Assert.IsNotNull(AssetDatabase.LoadAssetAtPath<GameObject>(ArtRoot + "/Props/sconce.prefab"));
        }

        [Test]
        public void Build_RejectsAModelWhoseSlotsAreNotKitMaterials()
        {
            // Outside Art/Models and Fixtures, ModelImport leaves the import alone: the FBX keeps its own materials.
            const string raw = Temp + "/raw.fbx";
            Assert.IsTrue(AssetDatabase.CopyAsset(Fixture, raw));

            var error = Assert.Throws<InvalidOperationException>(() => PropModels.Build(raw, PrefabPath));

            StringAssert.Contains("walnut", error.Message);
            Assert.IsFalse(File.Exists(PrefabPath), "nothing is saved from a model that fails");
        }

        [Test]
        public void ModelImport_AppliesThePropImportSettings()
        {
            var importer = (ModelImporter)AssetImporter.GetAtPath(Fixture);
            Assert.AreEqual(1f, importer.globalScale);
            Assert.AreEqual(ModelImporterMaterialImportMode.ImportStandard, importer.materialImportMode);
            Assert.IsFalse(importer.importAnimation);
            Assert.AreEqual(ModelImporterAnimationType.None, importer.animationType);
            Assert.IsFalse(importer.importCameras);
            Assert.IsFalse(importer.importLights);
            Assert.IsFalse(importer.isReadable);
            Assert.IsFalse(importer.addCollider);
        }

        [Test]
        public void ModelImport_DependsOnTheKitMaterialsItAssigns()
        {
            // An artifact dependency makes Unity reimport the model once a kit .mat it asked for appears (a model
            // imported before MaterialKit.Apply ran keeps an empty slot otherwise), moves or changes. Unity lists
            // a model's artifact dependencies only through this internal call (the Import Activity window uses it).
            var dependencies = typeof(AssetDatabase).GetMethod("GetImportedAssetImportDependenciesAsGUIDs",
                BindingFlags.NonPublic | BindingFlags.Static, null, new[] { typeof(string) }, null);
            Assert.IsNotNull(dependencies, "AssetDatabase.GetImportedAssetImportDependenciesAsGUIDs(string) is gone");
            string model = TempModels + "/deps.fbx";
            Assert.IsTrue(AssetDatabase.CopyAsset(Fixture, model));

            var guids = (string[])dependencies.Invoke(null, new object[] { model });

            foreach (var name in new[] { "walnut", "brass", "dark_walnut", "bulb" })
                CollectionAssert.Contains(guids,
                    AssetDatabase.AssetPathToGUID($"{MaterialKit.DefaultMaterialsDir}/{name}.mat"), name + ".mat");
        }

        [Test]
        public void ModelImport_MapsBlenderDuplicateNamesToTheKitMaterial()
        {
            var walnut = AssetDatabase.LoadAssetAtPath<Material>(MaterialKit.DefaultMaterialsDir + "/walnut.mat");
            var table = MaterialKit.Load();
            Assert.AreEqual(walnut, ModelImport.KitMaterial("walnut", table, "test"));
            Assert.AreEqual(walnut, ModelImport.KitMaterial("walnut.001", table, "test"), "Blender's .001 suffix is dropped");
        }

        [Test]
        public void ModelImport_LogsAnError_ForANameMissingFromTheTable()
        {
            LogAssert.Expect(LogType.Error, new Regex("not_a_kit_material.*materials.json"));
            Assert.IsNull(ModelImport.KitMaterial("not_a_kit_material", MaterialKit.Load(), "test"));
        }
    }
}
