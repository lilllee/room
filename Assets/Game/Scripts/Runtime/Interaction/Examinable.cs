using Workshop.Audio;
using UnityEngine.Localization;

namespace Workshop.Interaction
{
    /// <summary>
    /// Shows its description, switching to another once a flag is set (the clock after it runs again).
    /// Zooming is handled by the view layer via <see cref="Interactable.zoomView"/>.
    /// </summary>
    public sealed class Examinable : Interactable
    {
        public string changedWhen;
        public LocalizedString changedDescription = new();

        public override void Click()
        {
            AudioService.Play(Sfx.Examine);
            Say(!string.IsNullOrEmpty(changedWhen) && State.HasFlag(changedWhen) ? changedDescription : description);
        }
    }
}
