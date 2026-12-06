using UnityEngine.UIElements;

namespace Workshop.UI
{
    public static class Overlay
    {
        /// <summary>Instantiates a full-screen overlay tree into <paramref name="host"/> and returns its root.</summary>
        public static VisualElement Add(VisualElement host, VisualTreeAsset tree)
        {
            var container = tree.Instantiate();
            container.pickingMode = PickingMode.Ignore;
            container.AddToClassList("screen");
            host.Add(container);
            return container;
        }
    }
}
