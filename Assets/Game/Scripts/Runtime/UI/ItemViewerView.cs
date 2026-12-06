using UnityEngine.UIElements;
using Workshop.Content;

namespace Workshop.UI
{
    /// <summary>Shows an item up close; notes are shown as their full text on a paper card.</summary>
    public sealed class ItemViewerView
    {
        readonly Modal modal;
        readonly VisualElement icon;
        readonly Label title;
        readonly Label body;

        public ItemViewerView(VisualElement root)
        {
            modal = new Modal(root.Q("item-viewer"));
            icon = root.Q("viewer-icon");
            title = root.Q<Label>("viewer-title");
            body = root.Q<Label>("viewer-body");
            root.Q<Button>("viewer-close").clicked += modal.Close;
        }

        public bool IsOpen => modal.IsOpen;

        public void Open(ItemDef item)
        {
            if (item == null)
                return;
            Localized.Bind(title, item.displayName);
            Localized.Bind(body, item.IsNote ? item.readText : item.description);
            icon.style.display = item.IsNote || item.icon == null ? DisplayStyle.None : DisplayStyle.Flex;
            if (item.icon != null)
                icon.style.backgroundImage = new StyleBackground(item.icon);
            modal.Open();
        }

        public void Close() => modal.Close();
    }
}
