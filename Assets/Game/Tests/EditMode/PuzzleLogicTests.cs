using NUnit.Framework;
using Workshop.Core;

namespace Workshop.Tests
{
    public class PuzzleLogicTests
    {
        static SequenceLogic Books() =>
            new(new[] { "book_sun", "book_wave", "book_tree", "book_moon" });

        [Test]
        public void Sequence_CorrectOrder_Solved()
        {
            var logic = Books();
            Assert.AreEqual(SequenceResult.Progress, logic.Press("book_sun"));
            Assert.AreEqual(SequenceResult.Progress, logic.Press("book_wave"));
            Assert.AreEqual(SequenceResult.Progress, logic.Press("book_tree"));
            Assert.AreEqual(SequenceResult.Solved, logic.Press("book_moon"));
            Assert.IsTrue(logic.IsSolved);
        }

        [Test]
        public void Sequence_WrongMidway_ResetsAndReturnsWrong()
        {
            var logic = Books();
            logic.Press("book_sun");

            Assert.AreEqual(SequenceResult.Wrong, logic.Press("book_tree"));
            Assert.AreEqual(0, logic.Pressed.Count);
            Assert.IsFalse(logic.IsSolved);
        }

        [Test]
        public void Sequence_RepeatPress_Ignored()
        {
            var logic = Books();
            logic.Press("book_sun");

            Assert.AreEqual(SequenceResult.Progress, logic.Press("book_sun"));
            Assert.AreEqual(1, logic.Pressed.Count);
        }

        [Test]
        public void Sequence_AfterSolved_PressDoesNotChangeState()
        {
            var logic = Books();
            foreach (var id in new[] { "book_sun", "book_wave", "book_tree", "book_moon" })
                logic.Press(id);

            Assert.AreEqual(SequenceResult.Solved, logic.Press("book_sun"));
            Assert.AreEqual(4, logic.Pressed.Count);
        }

        [Test]
        public void Dial_From740_To1015_SolvedAfter3HourAnd7MinuteSteps()
        {
            var dial = new DialLogic(7, 40, 10, 15);
            for (int i = 0; i < 3; i++) dial.AdvanceHour();
            for (int i = 0; i < 6; i++) dial.AdvanceMinute();
            Assert.IsFalse(dial.IsSolved);

            dial.AdvanceMinute();

            Assert.AreEqual(10, dial.Hour);
            Assert.AreEqual(15, dial.Minute);
            Assert.IsTrue(dial.IsSolved);
        }

        [Test]
        public void Dial_MinuteWrap_DoesNotChangeHour()
        {
            var dial = new DialLogic(7, 55, 10, 15);
            dial.AdvanceMinute();

            Assert.AreEqual(0, dial.Minute);
            Assert.AreEqual(7, dial.Hour);
        }

        [Test]
        public void Dial_HourWraps12To1()
        {
            var dial = new DialLogic(12, 0, 10, 15);
            dial.AdvanceHour();

            Assert.AreEqual(1, dial.Hour);
        }

        [Test]
        public void Dial_AfterSolved_AdvanceIgnored()
        {
            var dial = new DialLogic(10, 10, 10, 15);
            dial.AdvanceMinute();
            dial.AdvanceHour();

            Assert.AreEqual(10, dial.Hour);
            Assert.IsTrue(dial.IsSolved);
        }

        [Test]
        public void CodeLock_Answer2130_Opens()
        {
            var lockLogic = new CodeLockLogic(4, new[] { 2, 1, 3, 0 });
            Cycle(lockLogic, 0, 2);
            Cycle(lockLogic, 1, 1);
            Cycle(lockLogic, 2, 3);

            Assert.IsTrue(lockLogic.TryOpen());
            Assert.IsTrue(lockLogic.IsSolved);
        }

        [Test]
        public void CodeLock_CycleWrapsToZero()
        {
            var lockLogic = new CodeLockLogic(4, new[] { 2, 1, 3, 0 });
            Cycle(lockLogic, 0, 5);

            Assert.AreEqual(1, lockLogic.Current[0]);
        }

        [Test]
        public void CodeLock_Wrong_ResetsAllToZero()
        {
            var lockLogic = new CodeLockLogic(4, new[] { 2, 1, 3, 0 });
            Cycle(lockLogic, 0, 1);
            Cycle(lockLogic, 3, 2);

            Assert.IsFalse(lockLogic.TryOpen());
            CollectionAssert.AreEqual(new[] { 0, 0, 0, 0 }, lockLogic.Current);
        }

        [Test]
        public void CodeLock_AfterSolved_CycleIgnored()
        {
            var lockLogic = new CodeLockLogic(4, new[] { 0, 0, 0, 0 });
            lockLogic.TryOpen();
            lockLogic.Cycle(0);

            Assert.AreEqual(0, lockLogic.Current[0]);
        }

        static void Cycle(CodeLockLogic logic, int dial, int times)
        {
            for (int i = 0; i < times; i++) logic.Cycle(dial);
        }
    }
}
