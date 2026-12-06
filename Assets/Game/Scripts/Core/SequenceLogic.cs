using System.Collections.Generic;

namespace Workshop.Core
{
    public enum SequenceResult { Progress, Wrong, Solved }

    /// <summary>Press ids in a fixed order; a wrong press resets progress.</summary>
    public sealed class SequenceLogic
    {
        readonly IReadOnlyList<string> answer;
        readonly List<string> pressed = new();

        public SequenceLogic(IReadOnlyList<string> answer) => this.answer = answer;

        public IReadOnlyList<string> Pressed => pressed;
        public bool IsSolved => pressed.Count == answer.Count;

        public SequenceResult Press(string id)
        {
            if (IsSolved)
                return SequenceResult.Solved;
            if (pressed.Contains(id))
                return SequenceResult.Progress;
            if (answer[pressed.Count] != id)
            {
                pressed.Clear();
                return SequenceResult.Wrong;
            }
            pressed.Add(id);
            return IsSolved ? SequenceResult.Solved : SequenceResult.Progress;
        }
    }
}
