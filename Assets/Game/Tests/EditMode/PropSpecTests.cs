using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using NUnit.Framework;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Workshop.EditorTools;

namespace Workshop.Tests
{
    public class PropSpecTests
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

        [Test]
        public void Describe_ListsEveryPropWithReadmeParts()
        {
            RoomBuilder.Build(new RoomBuilder.Options(ArtRoot, ScenePath));

            var spec = JObject.Parse(PropSpec.Describe(ScenePath));

            Assert.AreEqual(23, spec.Count, "22 props + room_shell");
            Assert.IsNotNull(spec["room_shell"]);
            CollectionAssert.IsSubsetOf(new[] { "HourHand", "MinuteHand", "PendulumDoor" }, Names(spec, "wall_clock", "parts"));
            CollectionAssert.IsSubsetOf(new[] { "Door", "Dial0", "Dial1", "Dial2", "Dial3", "Handle" }, Names(spec, "safe", "parts"));
            CollectionAssert.IsSubsetOf(new[] { "Book_sun", "Book_wave", "Book_tree", "Book_moon", "Panel" }, Names(spec, "bookshelf", "parts"));
            CollectionAssert.IsSubsetOf(new[] { "Drawer" }, Names(spec, "workbench", "parts"));
            CollectionAssert.IsSubsetOf(new[] { "music_box" }, Names(spec, "workbench", "anchors"));
            CollectionAssert.IsSubsetOf(new[] { "door", "window", "workbench" }, Names(spec, "room_shell", "anchors"));
            Assert.AreEqual(0f, (float)spec["wall_clock"]["parts"]["HourHand"]["euler"][2], 0.001f, "hands are described at rest, pointing +Y");
            Assert.AreEqual(1, ((JArray)spec["desk_lamp"]["lights"]).Count);

            foreach (var prop in spec.Properties())
                foreach (var v in (JArray)prop.Value["size"])
                    Assert.Greater((float)v, 0f, $"{prop.Name} has a size component of zero");
        }

        static string[] Names(JObject spec, string id, string section) =>
            ((JObject)spec[id][section]).Properties().Select(p => p.Name).ToArray();
    }
}
