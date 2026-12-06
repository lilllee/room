using UnityEngine.UIElements;
using Workshop.Audio;

namespace Workshop.UI
{
    /// <summary>Hover and click sounds for every button and filled inventory slot under a panel root.</summary>
    public static class UiSounds
    {
        /// <remarks>Registered in the trickle-down phase: buttons stop some events from bubbling back up.</remarks>
        public static void Attach(VisualElement root)
        {
            root.RegisterCallback<PointerOverEvent>(evt =>
            {
                if (Target(evt.target) is { } t && t.enabledInHierarchy)
                    AudioService.Play(Sfx.UiHover);
            }, TrickleDown.TrickleDown);
            root.RegisterCallback<ClickEvent>(evt =>
            {
                if (Target(evt.target) != null)
                    AudioService.Play(Sfx.UiClick);
            }, TrickleDown.TrickleDown);
            root.RegisterCallback<NavigationSubmitEvent>(evt =>
            {
                if (Target(evt.target) != null)
                    AudioService.Play(Sfx.UiClick);
            }, TrickleDown.TrickleDown);
        }

        static VisualElement Target(IEventHandler target)
        {
            for (var e = target as VisualElement; e != null; e = e.parent)
            {
                if (e is Button || e.ClassListContains("slot") && e.ClassListContains("filled"))
                    return e;
            }
            return null;
        }
    }
}
