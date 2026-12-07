using System.IO;
using System.Linq;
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

        [Test]
        public void Capture_AddsTheCodeShot_TheSafeWithItsDialsTurnedToTheCode()
        {
            RoomBuilder.Build(new RoomBuilder.Options(ArtRoot, ScenePath));

            ViewCapture.Capture(ScenePath, OutDir, 320, 180);

            string safe = Path.Combine(OutDir, "zoom_safe.png");
            string code = Path.Combine(OutDir, ViewCapture.CodeShot + ".png");
            Assert.AreEqual("zoom_safe_code", ViewCapture.CodeShot);
            FileAssert.Exists(code, "every capture run includes the safe with its dials at the code");
            CollectionAssert.AreNotEqual(File.ReadAllBytes(safe), File.ReadAllBytes(code),
                "the code shot shows the dials turned to the code (▲ ● ■ ★), unlike the plain safe view (all ★)");
        }

        [Test]
        public void Capture_AddsTheOpenShots_EachContainerCloseUpWithItsPuzzleSolved_AndTheDoorOpen()
        {
            CollectionAssert.AreEquivalent(
                new[] { "zoom_shelf_open", "zoom_desk_open", "zoom_clock_open", "zoom_safe_open", "zoom_painting_open",
                        "wall_n_door_open" },
                ViewCapture.OpenShots.Select(s => s.Shot),
                "the bookshelf panel, drawer, clock case and safe each get an open shot, the painting shows its lens with " +
                "'10:15' as the magnifier reveals it, and the north wall shows the door swung open as the ending does");
            RoomBuilder.Build(new RoomBuilder.Options(ArtRoot, ScenePath));

            ViewCapture.Capture(ScenePath, OutDir, 320, 180);

            foreach (var (shot, view, flag) in ViewCapture.OpenShots)
            {
                string closed = Path.Combine(OutDir, view + ".png");
                string open = Path.Combine(OutDir, shot + ".png");
                FileAssert.Exists(open, "every capture run includes the open shots");
                CollectionAssert.AreNotEqual(File.ReadAllBytes(closed), File.ReadAllBytes(open),
                    $"{shot} shows {view} with {flag} set: the part moved and the items inside it shown");
            }
        }
    }
}
