using NUnit.Framework;
using Workshop.Core;

namespace Workshop.Tests
{
    public class GameStateTests
    {
        [Test]
        public void SetFlag_Twice_EventFiresOnce()
        {
            var state = new GameState();
            int fired = 0;
            state.FlagSet += _ => fired++;

            Assert.IsTrue(state.SetFlag("p1_books"));
            Assert.IsFalse(state.SetFlag("p1_books"));

            Assert.AreEqual(1, fired);
            Assert.IsTrue(state.HasFlag("p1_books"));
        }

        [Test]
        public void RevealHint_CapsAtThree()
        {
            var state = new GameState();
            Assert.AreEqual(1, state.RevealHint("p1"));
            Assert.AreEqual(2, state.RevealHint("p1"));
            Assert.AreEqual(3, state.RevealHint("p1"));
            Assert.AreEqual(3, state.RevealHint("p1"));

            Assert.AreEqual(3, state.HintLevel("p1"));
            Assert.AreEqual(3, state.TotalHintsUsed);
        }

        [Test]
        public void TotalHintsUsed_SumsAcrossPuzzles()
        {
            var state = new GameState();
            state.RevealHint("p1");
            state.RevealHint("p2");
            state.RevealHint("p2");

            Assert.AreEqual(3, state.TotalHintsUsed);
            Assert.AreEqual(0, state.HintLevel("p3"));
        }

        [Test]
        public void Changed_FiresOnInventoryChange()
        {
            var state = new GameState();
            int count = 0;
            state.Changed += () => count++;

            state.Inventory.Add("key");

            Assert.AreEqual(1, count);
        }

        [Test]
        public void Changed_FiresOnNewFlagAndHint_NotOnRepeatFlag()
        {
            var state = new GameState();
            int count = 0;
            state.Changed += () => count++;

            state.SetFlag("a");
            state.SetFlag("a");
            state.RevealHint("p1");

            Assert.AreEqual(2, count);
        }
    }
}
