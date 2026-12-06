using System.IO;
using NUnit.Framework;
using UnityEditor;
using UnityEditor.SceneManagement;
using Workshop.EditorTools;

namespace Workshop.Tests
{
    public class ViewCaptureTests
    {
        const string Temp = "Assets/Game/Tests/Temp";
        const string ArtRoot = Temp + "/Art";
        const string ScenePath = Temp + "/Room.unity";
        static readonly string OutDir = Path.Combine(Path.GetTempPath(), "workshop_view_capture_tests");

        [SetUp]
        public void SetUp()
        {
            AssetDatabase.DeleteAsset(Temp);
            Directory.CreateDirectory(ArtRoot + "/Props");
            if (Directory.Exists(OutDir)) Directory.Delete(OutDir, true);
        }

        [TearDown]
        public void TearDown()
        {
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            AssetDatabase.DeleteAsset(Temp);
            if (Directory.Exists(OutDir)) Directory.Delete(OutDir, true);
        }

        [Test]
        public void Capture_AddsTheTuneShot_TheDeskWithTheCrankInAndTheFirstSymbolLit()
        {
            RoomBuilder.Build(new RoomBuilder.Options(ArtRoot, ScenePath));

            ViewCapture.Capture(ScenePath, OutDir, 320, 180);

            string desk = Path.Combine(OutDir, "zoom_desk.png");
            string tune = Path.Combine(OutDir, "zoom_desk_tune.png");
            FileAssert.Exists(desk);
            FileAssert.Exists(tune, "every capture run includes the tune shot");
            CollectionAssert.AreNotEqual(File.ReadAllBytes(desk), File.ReadAllBytes(tune),
                "the tune shot shows the inserted crank and a lit symbol, unlike the plain desk view");
        }
    }
}
