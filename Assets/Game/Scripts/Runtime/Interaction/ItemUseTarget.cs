using Workshop.Audio;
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
        /// <summary>The sound of the item going in: a key turning, a crank seating, a lens raised.</summary>
        public Sfx successSound = Sfx.Unlock;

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
                AudioService.Play(Sfx.Examine);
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

            AudioService.Play(successSound);
            // Solve before consuming: whatever happens in between, the item is never gone with the lock still shut.
            State.SetFlag(successFlag);
            if (consumeOnSuccess)
                inventory.Remove(selected);
            Say(successText);
            onSuccess.Invoke();
        }
    }
}
