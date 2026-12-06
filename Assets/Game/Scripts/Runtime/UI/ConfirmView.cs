using System;
using UnityEngine.UIElements;

namespace Workshop.UI
{
    /// <summary>A yes/no question on a paper card.</summary>
    public sealed class ConfirmView
    {
        readonly Modal modal;
        readonly Label text;
        Action onYes;

        public ConfirmView(VisualElement host, VisualTreeAsset tree)
        {
            var root = Overlay.Add(host, tree);
            modal = new Modal(root.Q("confirm"));
            text = root.Q<Label>("confirm-text");
            var yes = root.Q<Button>("confirm-yes");
            var no = root.Q<Button>("confirm-no");
            Localized.Bind(yes, "ui.yes");
            Localized.Bind(no, "ui.no");
            no.clicked += modal.Close;
            yes.clicked += () =>
            {
                modal.Close();
                onYes?.Invoke();
            };
        }

        public bool IsOpen => modal.IsOpen;

        public void Ask(string key, Action yes)
        {
            Localized.Bind(text, key);
            onYes = yes;
            modal.Open();
        }

        public void Close() => modal.Close();
    }
}
