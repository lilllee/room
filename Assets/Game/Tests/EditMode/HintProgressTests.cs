using NUnit.Framework;
using Workshop.Core;

namespace Workshop.Tests
{
    public class HintProgressTests
    {
        static readonly PuzzleStep[] Steps =
        {
            new("p1", "p1_books"),
            new("p2", "p2_drawer"),
            new("p3", "p3_painting"),
        };

        [Test]
        public void Current_ReturnsFirstUnsolved()
        {
            var state = new GameState();
            state.SetFlag("p1_books");
            state.SetFlag("p3_painting");

            Assert.AreEqual("p2", HintProgress.Current(Steps, state));
        }

        [Test]
        public void Current_AllSolved_ReturnsNull()
        {
            var state = new GameState();
            foreach (var step in Steps) state.SetFlag(step.SolvedFlag);

            Assert.IsNull(HintProgress.Current(Steps, state));
        }
    }
}
