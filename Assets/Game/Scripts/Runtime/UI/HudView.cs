using System;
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

        VisualElement root;
        Button left, right, back;
        InventoryBarView inventory;
        MessageView message;
        ItemViewerView viewer;
        HintPanelView hints;
        GameSession session;

        public UiBlocker Blocker { get; private set; }

        /// <summary>Other overlays (the pause menu) report themselves here.</summary>
        public Func<bool> ExtraModalOpen = () => false;

        public bool ModalOpen => viewer.IsOpen || hints.IsOpen || ExtraModalOpen();

        public event Action MenuRequested;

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
            root.Q<Button>("menu").clicked += () => MenuRequested?.Invoke();

            message = new MessageView(root.Q<Label>("message"));
            viewer = new ItemViewerView(root);
            hints = new HintPanelView(root, session.State, session.Room);
            inventory = new InventoryBarView(root.Q("slots"), session.State, session.Room, viewer.Open);
            root.Q<Button>("hint").clicked += () => { if (!ModalOpen) hints.Open(); };

            views.Fader = new ScreenFader(root.Q("fader"));
            Blocker = new UiBlocker(root.panel, () => ModalOpen);
            InteractionController.PointerBlocked = Blocker.IsBlocked;

            session.Message += message.Show;
            session.State.Inventory.Changed += inventory.Refresh;
            session.State.Changed += hints.Refresh;
            views.Changed += OnViewChanged;
            if (views.Current != null)
                OnViewChanged(views.Current);

            LocalizationSettings.SelectedLocaleChanged += OnLocaleChanged;
            ApplyStaticText();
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
            message.Tick();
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
        }
    }
}
