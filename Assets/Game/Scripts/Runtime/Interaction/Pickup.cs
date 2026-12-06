using Workshop.Audio;
using Workshop.Content;

namespace Workshop.Interaction
{
    public sealed class Pickup : Interactable
    {
        public ItemDef item;

        public static string GotFlag(string itemId) => "got_" + itemId;

        void Start()
        {
            if (State.HasFlag(GotFlag(item.id)))
                gameObject.SetActive(false);
        }

        public override void Click()
        {
            if (!State.Inventory.Add(item.id))
                return;
            AudioService.Play(Sfx.Pickup);
            State.SetFlag(GotFlag(item.id));
            Say(item.IsNote ? item.displayName : item.description);
            gameObject.SetActive(false);
        }
    }
}
