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
