using UnityEngine.UIElements;

namespace Workshop.UI
{
    /// <summary>A full-screen card overlay that fades in and closes when its backdrop is clicked.</summary>
    public sealed class Modal
    {
        readonly VisualElement element;

        public Modal(VisualElement element)
        {
            this.element = element;
            element.RegisterCallback<ClickEvent>(evt =>
            {
                if (evt.target == element)
                    Close();
            });
        }

        public bool IsOpen { get; private set; }

        public void Open()
        {
            IsOpen = true;
            element.AddToClassList("open");
            element.schedule.Execute(() => element.AddToClassList("shown"));
        }

        public void Close()
        {
            IsOpen = false;
            element.RemoveFromClassList("shown");
            element.RemoveFromClassList("open");
        }
    }
}
