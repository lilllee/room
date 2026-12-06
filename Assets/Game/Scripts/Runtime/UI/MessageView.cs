using UnityEngine;
using UnityEngine.Localization;
using UnityEngine.UIElements;

namespace Workshop.UI
{
    /// <summary>The line of text above the inventory: what the player just looked at or did.</summary>
    public sealed class MessageView
    {
        const float VisibleSeconds = 4f;

        readonly Label label;
        float hideAt;

        public MessageView(Label label) => this.label = label;

        public void Show(LocalizedString text)
        {
            Localized.Bind(label, text);
            label.AddToClassList("visible");
            hideAt = Time.unscaledTime + VisibleSeconds;
        }

        public void Hide() => label.RemoveFromClassList("visible");

        public void Tick()
        {
            if (Time.unscaledTime >= hideAt)
                Hide();
        }
    }
}
