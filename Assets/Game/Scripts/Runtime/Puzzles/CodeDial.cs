using UnityEngine;
using Workshop.Interaction;

namespace Workshop.Puzzles
{
    public sealed class CodeDial : Interactable
    {
        public CodeLockPuzzle owner;
        public int index;

        public override void Click() => owner.Cycle(index);

        /// <summary>Each symbol sits a quarter turn further round the drum.</summary>
        public void Show(int symbol) => transform.localRotation = Quaternion.Euler(symbol * 90f, 0f, 0f);
    }
}
