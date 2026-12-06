using Workshop.Interaction;

namespace Workshop.Puzzles
{
    public sealed class DialHand : Interactable
    {
        public DialPuzzle owner;
        public bool isHourHand;

        public override void Click()
        {
            if (owner.IsSolved)
            {
                Say(description);
                return;
            }
            if (isHourHand) owner.AdvanceHour();
            else owner.AdvanceMinute();
        }
    }
}
