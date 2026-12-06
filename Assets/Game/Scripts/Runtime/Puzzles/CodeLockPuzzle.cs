using Workshop.Audio;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Localization;
using Workshop.Content;
using Workshop.Core;
using Workshop.Interaction;

namespace Workshop.Puzzles
{
    /// <summary>The symbol safe (P6): four dials and a handle.</summary>
    public sealed class CodeLockPuzzle : MonoBehaviour
    {
        public PuzzleDef puzzle;
        public CodeDial[] dials = new CodeDial[0];
        public LocalizedString wrongText = new();
        public LocalizedString solvedText = new();

        CodeLockLogic logic;

        public IReadOnlyList<int> Current => logic.Current;
        GameState State => GameSession.Current.State;

        void Start()
        {
            logic = new CodeLockLogic(Symbols.All.Length, Symbols.SafeCode);
            if (State.HasFlag(puzzle.solvedFlag))
            {
                for (int dial = 0; dial < Symbols.SafeCode.Length; dial++)
                    for (int i = 0; i < Symbols.SafeCode[dial]; i++)
                        logic.Cycle(dial);
                logic.TryOpen();
            }
            UpdateDials();
        }

        public void Cycle(int dial)
        {
            logic.Cycle(dial);
            AudioService.Play(Sfx.DialTurn);
            UpdateDials();
        }

        public void TryOpen()
        {
            if (State.HasFlag(puzzle.solvedFlag))
            {
                GameSession.Current.Say(solvedText);
                return;
            }
            if (logic.TryOpen())
            {
                State.SetFlag(puzzle.solvedFlag);
                GameSession.Current.Say(solvedText);
                return;
            }
            Feedback.Shake(this);
            GameSession.Current.Say(wrongText);
            UpdateDials();
        }

        void UpdateDials()
        {
            for (int i = 0; i < dials.Length; i++)
                dials[i].Show(logic.Current[i]);
        }
    }
}
