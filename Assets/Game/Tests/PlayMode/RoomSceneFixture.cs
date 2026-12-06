using System.Collections;
using System.IO;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.Localization.Settings;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using UnityEngine.UIElements;
using Workshop.Settings;
using Workshop.UI;
using Workshop.View;

namespace Workshop.Tests
{
    /// <summary>Loads the generated room scene, with an isolated save file, for UI and playthrough tests.</summary>
    public abstract class RoomSceneFixture
    {
        protected const string RoomScene = "Assets/Game/Scenes/Room01.unity";
        protected const string TitleScene = "Assets/Game/Scenes/Title.unity";

        protected GameSession Session => GameSession.Current;
        protected HudView Hud { get; private set; }
        protected ViewController Views { get; private set; }
        protected VisualElement Root => Hud.GetComponent<UIDocument>().rootVisualElement;
        string saveDir;
        protected string SavePath => GameSession.SavePathOverride;

        [UnitySetUp]
        public IEnumerator LoadRoom()
        {
            saveDir = Path.Combine(Application.temporaryCachePath, "RoomSceneTests");
            if (Directory.Exists(saveDir)) Directory.Delete(saveDir, true);
            GameSession.SavePathOverride = Path.Combine(saveDir, "save.json");
            SettingsService.PathOverride = Path.Combine(saveDir, "settings.json");
            yield return LocalizationSettings.InitializationOperation;
            LocalizationSettings.SelectedLocale = LocalizationSettings.AvailableLocales.GetLocale("ko");
            yield return LoadRoomScene(continueSave: false);
        }

        protected static IEnumerator LoadScene(string path)
        {
#if UNITY_EDITOR
            yield return UnityEditor.SceneManagement.EditorSceneManager.LoadSceneAsyncInPlayMode(
                path, new LoadSceneParameters(LoadSceneMode.Single));
#else
            yield break;
#endif
        }

        protected IEnumerator LoadRoomScene(bool continueSave)
        {
            GameSession.PendingContinue = continueSave;
            yield return LoadScene(RoomScene);
            yield return null;
            yield return null;
            Hud = Object.FindFirstObjectByType<HudView>();
            Views = Object.FindFirstObjectByType<ViewController>();
            Assert.IsNotNull(Hud, "room scene has a HUD");
        }

        [UnityTearDown]
        public IEnumerator Cleanup()
        {
            // Leave an empty scene behind so later fixtures do not run inside the room.
            var room = SceneManager.GetActiveScene();
            SceneManager.SetActiveScene(SceneManager.CreateScene("AfterRoom" + System.Guid.NewGuid().ToString("N")));
            if (room.IsValid() && room.isLoaded)
                yield return SceneManager.UnloadSceneAsync(room);
            GameSession.SavePathOverride = null;
            SettingsService.PathOverride = null;
            if (Directory.Exists(saveDir)) Directory.Delete(saveDir, true);
        }

        protected static void Click(VisualElement element, int clickCount = 1)
        {
            if (element is Button button)
            {
                // Buttons fire 'clicked' through their Clickable manipulator, which a submit drives directly.
                using var submit = NavigationSubmitEvent.GetPooled();
                submit.target = button;
                button.SendEvent(submit);
                return;
            }
            var system = new Event { type = EventType.MouseUp, button = 0, clickCount = clickCount };
            using var click = ClickEvent.GetPooled(system);
            click.target = element;
            element.SendEvent(click);
        }

        protected static IEnumerator Frames(int count)
        {
            for (int i = 0; i < count; i++) yield return null;
        }

        protected static Vector2 ScreenCenterOf(VisualElement element)
        {
            // ScreenToPanel is a scale plus offset; invert it from two sample points.
            var origin = RuntimePanelUtils.ScreenToPanel(element.panel, Vector2.zero);
            var unit = RuntimePanelUtils.ScreenToPanel(element.panel, Vector2.one) - origin;
            var center = element.worldBound.center;
            var flipped = new Vector2((center.x - origin.x) / unit.x, (center.y - origin.y) / unit.y);
            return new Vector2(flipped.x, Screen.height - flipped.y);
        }
    }
}
