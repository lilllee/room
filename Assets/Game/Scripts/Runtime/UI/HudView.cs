using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Localization;
using UnityEngine.Localization.Settings;
using UnityEngine.UIElements;
using Workshop.Interaction;
using Workshop.View;

namespace Workshop.UI
{
    /// <summary>The in-room HUD: navigation arrows, hint button, message line, inventory, item viewer and hint panel.</summary>
    [RequireComponent(typeof(UIDocument))]
    [DefaultExecutionOrder(-50)]
    public sealed class HudView : MonoBehaviour
    {
        public ViewController views;
        public VisualTreeAsset pauseTree;
        public VisualTreeAsset settingsTree;

        VisualElement root;
        Button left, right, back;
        InventoryBarView inventory;
        MessageView message;
        ItemViewerView viewer;
        HintPanelView hints;
        PauseMenuView pause;
        SettingsView settings;
        GameSession session;
        readonly List<Func<bool>> overlays = new();

        public UiBlocker Blocker { get; private set; }

        public VisualElement Overlays => root.Q("overlays");
        public ScreenFader Fader { get; private set; }

        public bool ModalOpen =>
            viewer.IsOpen || hints.IsOpen || pause.IsOpen || settings.IsOpen || overlays.Any(open => open());

        /// <summary>Other overlays (the ending) report whether they are open, so the world ignores clicks.</summary>
        public void RegisterOverlay(Func<bool> isOpen) => overlays.Add(isOpen);

        void Start()
        {
            session = GameSession.Current;
            root = GetComponent<UIDocument>().rootVisualElement;

            left = root.Q<Button>("nav-left");
            right = root.Q<Button>("nav-right");
            back = root.Q<Button>("nav-back");
            left.clicked += () => { if (!ModalOpen) views.TurnLeft(); };
            right.clicked += () => { if (!ModalOpen) views.TurnRight(); };
            back.clicked += () => { if (!ModalOpen) views.Back(); };
            root.Q<Button>("menu").clicked += () => { if (!ModalOpen) OpenPause(); };

            message = new MessageView(root.Q<Label>("message"));
            viewer = new ItemViewerView(root);
            hints = new HintPanelView(root, session.State, session.Room);
            inventory = new InventoryBarView(root.Q("slots"), session.State, session.Room, viewer.Open);
            root.Q<Button>("hint").clicked += () => { if (!ModalOpen) hints.Open(); };

            // Settings is added after pause so it draws above it; opening it swaps the pause menu out.
            pause = new PauseMenuView(Overlays, pauseTree, OpenSettingsFromPause, () => StartCoroutine(SceneFlow.ToTitle(Fader)));
            settings = new SettingsView(Overlays, settingsTree);

            Fader = new ScreenFader(root.Q("fader"));
            views.Fader = Fader;
            Blocker = new UiBlocker(root.panel, () => ModalOpen);
            InteractionController.PointerBlocked = Blocker.IsBlocked;

            session.Message += message.Show;
            session.State.Inventory.Changed += inventory.Refresh;
            session.State.Changed += hints.Refresh;
            views.Changed += OnViewChanged;
            if (views.Current != null)
                OnViewChanged(views.Current);

            UiSounds.Attach(root);
            LocalizationSettings.SelectedLocaleChanged += OnLocaleChanged;
            ApplyStaticText();

            if (SceneFlow.ArrivingFromBlack)
            {
                SceneFlow.ConsumeArrival();
                root.Q("fader").style.opacity = 1f;
                StartCoroutine(Fader.FadeIn(0.8f));
            }
        }

        void OnDestroy()
        {
            InteractionController.PointerBlocked = () => false;
            LocalizationSettings.SelectedLocaleChanged -= OnLocaleChanged;
            if (session != null)
            {
                session.Message -= message.Show;
                session.State.Inventory.Changed -= inventory.Refresh;
                session.State.Changed -= hints.Refresh;
            }
            if (views != null)
                views.Changed -= OnViewChanged;
        }

        void Update()
        {
            if (message == null)
                return;
            // Runs before InteractionController (see DefaultExecutionOrder), so a click that
            // says something new hides the old line first and then shows its own.
            if (Mouse.current != null && Mouse.current.leftButton.wasPressedThisFrame)
                OnPointerPressed();
            if (Keyboard.current != null && Keyboard.current.escapeKey.wasPressedThisFrame)
                OnEscape();
            message.Tick();
        }

        /// <summary>Escape closes the innermost card, then the pause menu; with nothing open it pauses.</summary>
        void OnEscape()
        {
            if (overlays.Any(open => open())) return;
            if (settings.IsOpen) settings.Close();
            else if (CloseTopModal()) { }
            else if (pause.IsOpen) pause.Close();
            else OpenPause();
        }

        void OpenSettingsFromPause()
        {
            pause.Close();
            settings.Open(closed: pause.Open);
        }

        public void OpenPause()
        {
            CloseTopModal();
            pause.Open();
        }

        /// <summary>Closes every card and menu, e.g. when the ending takes over the screen.</summary>
        public void CloseAll()
        {
            viewer.Close();
            hints.Close();
            pause.Close();
            settings.Close();
            pause.Close();
        }

        /// <summary>A press anywhere dismisses the current message.</summary>
        public void OnPointerPressed() => message.Hide();

        /// <summary>Closes whichever card is open; returns false when none was.</summary>
        public bool CloseTopModal()
        {
            if (viewer.IsOpen) { viewer.Close(); return true; }
            if (hints.IsOpen) { hints.Close(); return true; }
            return false;
        }

        void OnViewChanged(ViewPoint view)
        {
            bool wall = view.IsWall;
            left.style.display = wall ? DisplayStyle.Flex : DisplayStyle.None;
            right.style.display = wall ? DisplayStyle.Flex : DisplayStyle.None;
            back.style.display = wall ? DisplayStyle.None : DisplayStyle.Flex;
            message.Hide();
        }

        void OnLocaleChanged(Locale _) => ApplyStaticText();

        void ApplyStaticText()
        {
            Localized.Bind(root.Q<Label>("hint-label"), "ui.hint");
            Localized.Bind(root.Q<Label>("hint-title"), "ui.hint");
            Localized.Bind(root.Q<Button>("hint-more"), "ui.hint_more");
            Localized.Bind(root.Q<Button>("hint-close"), "ui.close");
            Localized.Bind(root.Q<Button>("viewer-close"), "ui.close");
            hints.Refresh();
            pause.ApplyText();
            settings.ApplyText();
        }
    }
}
