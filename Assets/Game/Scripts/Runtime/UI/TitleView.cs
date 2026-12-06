using UnityEngine;
using UnityEngine.Localization;
using UnityEngine.Localization.Settings;
using UnityEngine.UIElements;

namespace Workshop.UI
{
    /// <summary>Continue (only with a save), new game (confirming over a save), settings, quit.</summary>
    [RequireComponent(typeof(UIDocument))]
    public sealed class TitleView : MonoBehaviour
    {
        public Texture2D background;
        public VisualTreeAsset confirmTree;
        public VisualTreeAsset settingsTree;

        VisualElement root;
        ConfirmView confirm;
        SettingsView settings;
        ScreenFader fader;
        bool leaving;

        void Start()
        {
            root = GetComponent<UIDocument>().rootVisualElement;
            var screen = root.Q("title-screen");
            if (background != null)
                screen.style.backgroundImage = new StyleBackground(background);
            fader = new ScreenFader(root.Q("fader"));

            var overlays = root.Q("overlays");
            confirm = new ConfirmView(overlays, confirmTree);
            settings = new SettingsView(overlays, settingsTree);

            var cont = root.Q<Button>("continue");
            cont.style.display = GameSession.HasSave ? DisplayStyle.Flex : DisplayStyle.None;
            cont.clicked += () => Enter(continueSave: true);
            root.Q<Button>("new-game").clicked += () =>
            {
                if (GameSession.HasSave)
                    confirm.Ask("ui.confirm_new", () => Enter(continueSave: false));
                else
                    Enter(continueSave: false);
            };
            root.Q<Button>("settings-button").clicked += () => settings.Open();
            root.Q<Button>("quit").clicked += Application.Quit;

            UiSounds.Attach(root);
            LocalizationSettings.SelectedLocaleChanged += OnLocaleChanged;
            ApplyText();

            if (SceneFlow.ArrivingFromBlack)
            {
                SceneFlow.ConsumeArrival();
                root.Q("fader").style.opacity = 1f;
                StartCoroutine(fader.FadeIn(0.8f));
            }
        }

        void OnDestroy() => LocalizationSettings.SelectedLocaleChanged -= OnLocaleChanged;

        void Update()
        {
            if (UnityEngine.InputSystem.Keyboard.current?.escapeKey.wasPressedThisFrame == true)
            {
                if (confirm.IsOpen) confirm.Close();
                else if (settings.IsOpen) settings.Close();
            }
        }

        void Enter(bool continueSave)
        {
            if (leaving)
                return;
            leaving = true;
            StartCoroutine(SceneFlow.ToRoom(fader, continueSave));
        }

        void OnLocaleChanged(Locale _) => ApplyText();

        void ApplyText()
        {
            Localized.Bind(root.Q<Label>("game-title"), "ui.title");
            Localized.Bind(root.Q<Button>("continue"), "ui.continue");
            Localized.Bind(root.Q<Button>("new-game"), "ui.new_game");
            Localized.Bind(root.Q<Button>("settings-button"), "ui.settings");
            Localized.Bind(root.Q<Button>("quit"), "ui.quit");
            settings?.ApplyText();
        }
    }
}
