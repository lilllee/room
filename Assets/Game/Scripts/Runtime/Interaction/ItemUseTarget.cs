using UnityEngine.Events;
using UnityEngine.Localization;

namespace Workshop.Interaction
{
    /// <summary>A lock, slot or surface that reacts to one specific inventory item.</summary>
    public sealed class ItemUseTarget : Interactable
    {
        public string requiredItem;
        public string successFlag;
        public bool consumeOnSuccess = true;
        /// <summary>Run <see cref="onSuccess"/> again on later clicks (the music box replays its tune).</summary>
        public bool repeatOnClick;
        public LocalizedString lockedText = new();
        public LocalizedString successText = new();
        public UnityEvent onSuccess = new();

        public bool IsSolved => State.HasFlag(successFlag);

        public override void Click()
        {
            var inventory = State.Inventory;
            string selected = inventory.Selected;

            if (IsSolved)
            {
                inventory.Select(null);
                Say(successText.IsEmpty ? description : successText);
                if (repeatOnClick)
                    onSuccess.Invoke();
                return;
            }

            if (selected == null)
            {
                Say(lockedText.IsEmpty ? description : lockedText);
                return;
            }

            inventory.Select(null);
            if (selected != requiredItem)
            {
                Say(Texts.Get("msg.wrong_item"));
                Feedback.Shake(this);
                return;
            }

            if (consumeOnSuccess)
                inventory.Remove(selected);
            State.SetFlag(successFlag);
            Say(successText);
            onSuccess.Invoke();
        }
    }
}
