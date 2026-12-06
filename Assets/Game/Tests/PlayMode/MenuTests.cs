using System.Collections;
using System.IO;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;
using UnityEngine.UIElements;
using Workshop.Interaction;
using Workshop.Settings;
using Workshop.UI;

namespace Workshop.Tests
{
    public class MenuTests : RoomSceneFixture
    {
        VisualElement TitleRoot => Object.FindFirstObjectByType<TitleView>().GetComponent<UIDocument>().rootVisualElement;

        [UnityTest]
        public IEnumerator Title_ContinueHidden_WhenNoSave()
        {
            yield return LoadScene(TitleScene);
            yield return Frames(3);

            Assert.AreEqual(DisplayStyle.None, TitleRoot.Q("continue").resolvedStyle.display);
            Assert.AreEqual(DisplayStyle.Flex, TitleRoot.Q("new-game").resolvedStyle.display);
        }

        [UnityTest]
        public IEnumerator Title_ContinueShown_WhenSaveExists()
        {
            Session.State.SetFlag("p1_books");      // autosaves
            Assert.IsTrue(File.Exists(SavePath));

            yield return LoadScene(TitleScene);
            yield return Frames(3);

            Assert.AreEqual(DisplayStyle.Flex, TitleRoot.Q("continue").resolvedStyle.display);
        }

        [UnityTest]
        public IEnumerator Title_NewGameWithSave_AsksToConfirm()
        {
            Session.State.SetFlag("p1_books");
            yield return LoadScene(TitleScene);
            yield return Frames(3);

            Click(TitleRoot.Q<Button>("new-game"));
            yield return null;

            Assert.IsTrue(TitleRoot.Q("confirm").ClassListContains("open"));
            Assert.IsTrue(File.Exists(SavePath), "nothing is deleted before the player confirms");
        }

        [Test]
        public void Settings_CorruptFile_LoadsDefaults()
        {
            Directory.CreateDirectory(Path.GetDirectoryName(SettingsService.PathOverride));
            File.WriteAllText(SettingsService.PathOverride, "{ this is not json");

            var settings = SettingsService.Load();

            Assert.AreEqual(0.8f, settings.master);
            Assert.AreEqual("ko", settings.locale);
            Assert.IsTrue(File.Exists(SettingsService.PathOverride + ".bak"));
        }

        [UnityTest]
        public IEnumerator Settings_ChangingVolume_AppliesAndSaves()
        {
            Hud.OpenPause();
            Click(Root.Q<Button>("pause-settings"));
            yield return null;

            Root.Q<Slider>("vol-music").value = 0.25f;
            yield return null;

            Assert.AreEqual(0.25f, SettingsService.Current.music, 1e-4f);
            var saved = JsonUtility.FromJson<Workshop.Core.SettingsData>(File.ReadAllText(SettingsService.PathOverride));
            Assert.AreEqual(0.25f, saved.music, 1e-4f);
        }

        [UnityTest]
        public IEnumerator SettingsFromPause_ReplacesPause_AndReturnsOnClose()
        {
            Hud.OpenPause();
            Click(Root.Q<Button>("pause-settings"));
            yield return null;
            Assert.IsFalse(Root.Q("pause").ClassListContains("open"), "pause hides behind settings");
            Assert.IsTrue(Root.Q("settings").ClassListContains("open"));

            Click(Root.Q<Button>("settings-close"));
            yield return null;
            Assert.IsTrue(Root.Q("pause").ClassListContains("open"), "closing settings returns to pause");
        }

        [UnityTest]
        public IEnumerator Pause_BlocksWorldClicks_AndResumes()
        {
            Hud.OpenPause();
            yield return null;
            Assert.IsTrue(Root.Q("pause").ClassListContains("open"));
            Assert.IsTrue(InteractionController.PointerBlocked());

            Click(Root.Q<Button>("pause-resume"));
            yield return null;
            Assert.IsFalse(Root.Q("pause").ClassListContains("open"));
        }

        [UnityTest]
        public IEnumerator Escape_DeletesSave_ShowsEnding()
        {
            var ending = Object.FindFirstObjectByType<EndingView>();
            ending.doorSeconds = 0.05f;
            ending.whiteSeconds = 0.05f;
            ending.lineSeconds = 0.05f;
            Session.State.SetFlag("p1_books");
            Session.State.RevealHint("p2");
            Assert.IsTrue(File.Exists(SavePath));

            Session.State.SetFlag(Session.Room.escapeFlag);
            Assert.IsFalse(File.Exists(SavePath), "escaping deletes the save");
            yield return new WaitForSeconds(0.6f);

            Assert.IsTrue(Root.Q("ending").ClassListContains("open"));
            Assert.AreEqual("문 밖은 이른 아침이었다.", Root.Q<Label>("ending-1").text);
            Assert.AreEqual("작업실 열쇠는 이제 내 주머니에 있다.", Root.Q<Label>("ending-2").text);
            Assert.AreEqual("힌트 1회 사용", Root.Q<Label>("ending-hints").text);
            Assert.IsTrue(InteractionController.PointerBlocked());
        }
    }
}
