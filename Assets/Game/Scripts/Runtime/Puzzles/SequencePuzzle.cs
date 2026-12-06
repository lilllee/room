using Workshop.Audio;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Localization;
using Workshop.Content;
using Workshop.Core;
using Workshop.Interaction;

namespace Workshop.Puzzles
{
    /// <summary>Books pressed in order (P1). Each press pushes a book in; a wrong one pops them all out.</summary>
    public sealed class SequencePuzzle : MonoBehaviour
    {
        public PuzzleDef puzzle;
        public string[] answer;
        public LocalizedString wrongText = new();
        public LocalizedString solvedText = new();

        readonly List<SequenceButton> buttons = new();
        SequenceLogic logic;

        GameState State => GameSession.Current.State;

        public void Register(SequenceButton button)
        {
            buttons.Add(button);
            if (State.HasFlag(puzzle.solvedFlag))
                button.SetPressed(true);
        }

        void Start() => logic = new SequenceLogic(answer);

        public void Press(SequenceButton button)
        {
            AudioService.Play(Sfx.BookPush);
            if (State.HasFlag(puzzle.solvedFlag))
            {
                GameSession.Current.Say(button.description);
                return;
            }

            switch (logic.Press(button.id))
            {
                case SequenceResult.Progress:
                    button.SetPressed(true);
                    GameSession.Current.Say(button.description);
                    break;
                case SequenceResult.Wrong:
                    foreach (var b in buttons) b.SetPressed(false);
                    Feedback.Shake(this);
                    GameSession.Current.Say(wrongText);
                    break;
                case SequenceResult.Solved:
                    button.SetPressed(true);
                    State.SetFlag(puzzle.solvedFlag);
                    GameSession.Current.Say(solvedText);
                    break;
            }
        }
    }
}
