using System.Collections.Generic;
using System.Linq;

namespace Workshop.Core
{
    /// <summary>Dials that each cycle through symbol indices; a wrong attempt resets every dial.</summary>
    public sealed class CodeLockLogic
    {
        readonly int symbolCount;
        readonly int[] answer;
        readonly int[] current;

        public CodeLockLogic(int symbolCount, IReadOnlyList<int> answer)
        {
            this.symbolCount = symbolCount;
            this.answer = answer.ToArray();
            current = new int[answer.Count];
        }

        public IReadOnlyList<int> Current => current;
        public bool IsSolved { get; private set; }

        public void Cycle(int dial)
        {
            if (!IsSolved)
                current[dial] = (current[dial] + 1) % symbolCount;
        }

        public bool TryOpen()
        {
            if (IsSolved)
                return true;
            IsSolved = current.SequenceEqual(answer);
            if (!IsSolved)
                System.Array.Clear(current, 0, current.Length);
            return IsSolved;
        }
    }
}
