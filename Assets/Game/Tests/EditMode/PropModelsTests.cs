using System;
using System.IO;
using System.Linq;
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
            Assert.AreEqual(4, prefab.GetComponentsInChildren<BoxCollider>(true).Length);

            AssertBoxes(prefab.transform,
                (new Vector3(-0.075f, 0.1f, -0.1f), new Vector3(0.15f, 0.2f, 0.2f)),
                (new Vector3(0.075f, 0.1f, -0.1f), new Vector3(0.15f, 0.2f, 0.2f)));
            AssertBoxes(Find(prefab, "Lid"), (new Vector3(0f, 0.21f, -0.1f), new Vector3(0.3f, 0.02f, 0.2f)));
            AssertBoxes(Find(prefab, "Lamp"), (new Vector3(0.1f, 0.15f, -0.22f), new Vector3(0.04f, 0.04f, 0.04f)));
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
            Assert.AreEqual(4, renderers.Length, "body, lid board, socket and bulb");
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
