using System;
using UnityEngine.UIElements;

namespace Workshop.UI
{
    /// <summary>Resume, settings, back to title.</summary>
    public sealed class PauseMenuView
    {
        readonly Modal modal;
        readonly VisualElement root;

        public PauseMenuView(VisualElement host, VisualTreeAsset tree, Action openSettings, Action toTitle)
        {
            root = Overlay.Add(host, tree);
            modal = new Modal(root.Q("pause"));
            root.Q<Button>("pause-resume").clicked += modal.Close;
            root.Q<Button>("pause-settings").clicked += openSettings;
            root.Q<Button>("pause-title-button").clicked += toTitle;
            ApplyText();
        }

        public bool IsOpen => modal.IsOpen;
        public void Open() => modal.Open();
        public void Close() => modal.Close();

        public void ApplyText()
        {
            Localized.Bind(root.Q<Label>("pause-title"), "ui.title");
            Localized.Bind(root.Q<Button>("pause-resume"), "ui.resume");
            Localized.Bind(root.Q<Button>("pause-settings"), "ui.settings");
            Localized.Bind(root.Q<Button>("pause-title-button"), "ui.to_title");
        }
    }
}
