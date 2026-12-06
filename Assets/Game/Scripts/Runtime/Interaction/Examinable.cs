namespace Workshop.Interaction
{
    /// <summary>Shows its description; zooming is handled by the view layer via <see cref="Interactable.zoomView"/>.</summary>
    public sealed class Examinable : Interactable
    {
        public override void Click() => Say(description);
    }
}
