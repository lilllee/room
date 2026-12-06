using System.IO;
using System.Linq;
using NUnit.Framework;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Workshop.EditorTools;
using Workshop.Interaction;
using Workshop.Puzzles;
using Workshop.View;

namespace Workshop.Tests
{
    public class RoomBuilderTests
    {
        const string Temp = "Assets/Game/Tests/Temp";
        const string ArtRoot = Temp + "/Art";
        const string ScenePath = Temp + "/Room.unity";

        [SetUp]
        public void SetUp()
        {
            AssetDatabase.DeleteAsset(Temp);
            Directory.CreateDirectory(ArtRoot + "/Props");
        }

        [TearDown]
        public void TearDown()
        {
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            AssetDatabase.DeleteAsset(Temp);
        }

        static void Build() => RoomBuilder.Build(new RoomBuilder.Options(ArtRoot, ScenePath));

        [Test]
        public void Build_KeepsExistingArtPrefab_AndFitsColliderToIt()
        {
            var custom = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            custom.transform.localScale = Vector3.one * 0.8f;
            PrefabUtility.SaveAsPrefabAsset(custom, ArtRoot + "/Props/wall_clock.prefab");
            Object.DestroyImmediate(custom);

            Build();

            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(ArtRoot + "/Props/wall_clock.prefab");
            Assert.AreEqual("Sphere", prefab.GetComponent<MeshFilter>().sharedMesh.name);

            EditorSceneManager.OpenScene(ScenePath);
            var region = Object.FindObjectsByType<Examinable>(FindObjectsSortMode.None)
                .Single(e => e.zoomView == "zoom_clock");
            var bounds = region.GetComponent<BoxCollider>().bounds;
            Assert.That(bounds.size.y, Is.EqualTo(0.8f).Within(0.1f), "region collider follows the replacement art");
        }

        [Test]
        public void Build_WithRebuiltPlaceholders_KeepsTheKitMaterialsFromTheTable()
        {
            RoomBuilder.Build(new RoomBuilder.Options(ArtRoot, ScenePath, rebuildPlaceholders: true));

            var walnut = AssetDatabase.LoadAssetAtPath<Material>(ArtRoot + "/Materials/walnut.mat");
            var albedo = AssetDatabase.LoadAssetAtPath<Texture2D>(MaterialKit.DefaultKitDir + "/walnut_albedo.png");
            Assert.IsNotNull(albedo, "the baked kit albedo is committed");
            Assert.AreEqual(albedo, walnut.GetTexture("_BaseMap"), "the table's baked albedo, not the placeholder wood texture");
            Assert.IsTrue(walnut.IsKeywordEnabled("_EMISSION"), "hover highlights need _EMISSION");
            Assert.AreEqual(MaterialGlobalIlluminationFlags.RealtimeEmissive, walnut.globalIlluminationFlags,
                "the GI flag that keeps _EMISSION through URP's validation on load");
        }

        static DialHand HourHand() =>
            Object.FindObjectsByType<DialHand>().Single(h => h.isHourHand);

        static void AssertNear(Vector3 expected, Vector3 actual, string message) =>
            Assert.Less(Vector3.Distance(expected, actual), 1e-5f, $"{message}: expected {expected}, got {actual}");

        [Test]
        public void Build_PlaceholderClock_WidensTheThinHandBoxes()
        {
            Build();

            EditorSceneManager.OpenScene(ScenePath);
            var box = HourHand().GetComponentInChildren<BoxCollider>();
            AssertNear(new Vector3(2.5f, 1.1f, 2f), box.size, "a placeholder blade's box is widened to be clickable");
        }

        [Test]
        public void Build_ModelClock_KeepsTheHandBoxesFromTheModel()
        {
            // Model art (no placeholder label): each hand carries the boxes PropModels made from its COL_ boxes.
            var clock = new GameObject("wall_clock");
            foreach (var name in new[] { "HourHand", "MinuteHand" })
            {
                var hand = new GameObject(name);
                hand.transform.SetParent(clock.transform, false);
                var box = hand.AddComponent<BoxCollider>();
                box.center = new Vector3(0f, 0.07f, -0.01f);
                box.size = new Vector3(0.05f, 0.16f, 0.02f);
            }
            PrefabUtility.SaveAsPrefabAsset(clock, ArtRoot + "/Props/wall_clock.prefab");
            Object.DestroyImmediate(clock);

            Build();

            EditorSceneManager.OpenScene(ScenePath);
            var hour = HourHand().GetComponent<BoxCollider>();
            AssertNear(new Vector3(0.05f, 0.16f, 0.02f), hour.size, "the model's own box is left as modelled");
            AssertNear(new Vector3(0f, 0.07f, -0.01f), hour.center, "the model's own box is left as modelled");
        }

        [Test]
        public void Build_CreatesPlaceholderArt_AndWiresEveryPuzzle()
        {
            Build();

            Assert.IsTrue(File.Exists(ArtRoot + "/Props/wall_clock.prefab"));
            EditorSceneManager.OpenScene(ScenePath);

            Assert.AreEqual(9, Object.FindObjectsByType<ViewPoint>(FindObjectsSortMode.None).Length);
            Assert.AreEqual(4, Object.FindObjectsByType<SequenceButton>(FindObjectsSortMode.None).Length);
            Assert.AreEqual(2, Object.FindObjectsByType<DialHand>(FindObjectsSortMode.None).Length);
            Assert.AreEqual(4, Object.FindObjectsByType<CodeDial>(FindObjectsSortMode.None).Length);
            Assert.AreEqual(8, Object.FindObjectsByType<Pickup>(FindObjectsInactive.Include, FindObjectsSortMode.None).Length,
                "all eight pickups exist, some hidden until their puzzle is solved");
        }
    }
}
