using Workshop.Interaction;

namespace Workshop.Puzzles
{
    public sealed class CodeHandle : Interactable
    {
        public CodeLockPuzzle owner;

        public override void Click() => owner.TryOpen();
    }
}
