using System.Collections.Generic;

namespace Workshop.Core
{
    public readonly struct PuzzleStep
    {
        public PuzzleStep(string id, string solvedFlag)
        {
            Id = id;
            SolvedFlag = solvedFlag;
        }

        public string Id { get; }
        public string SolvedFlag { get; }
    }

    public static class HintProgress
    {
        /// <summary>The first puzzle in room order that is not solved yet, or null when all are.</summary>
        public static string Current(IReadOnlyList<PuzzleStep> steps, GameState state)
        {
            foreach (var step in steps)
                if (!state.HasFlag(step.SolvedFlag))
                    return step.Id;
            return null;
        }
    }
}
