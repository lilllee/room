using Workshop.Audio;
using UnityEngine;
using UnityEngine.Localization;
using Workshop.Content;
using Workshop.Core;

namespace Workshop.Puzzles
{
    /// <summary>The stopped wall clock (P4): set the hands to the time hidden in the painting.</summary>
    public sealed class DialPuzzle : MonoBehaviour
    {
        public PuzzleDef puzzle;
        public int startHour = 7;
        public int startMinute = 40;
        public int targetHour = 10;
        public int targetMinute = 15;
        public Transform hourHand;
        public Transform minuteHand;
        public LocalizedString solvedText = new();

        DialLogic logic;

        public int Hour => logic.Hour;
        public int Minute => logic.Minute;
        public bool IsSolved => logic.IsSolved;

        void Start()
        {
            bool solved = GameSession.Current.State.HasFlag(puzzle.solvedFlag);
            logic = solved
                ? new DialLogic(targetHour, targetMinute, targetHour, targetMinute)
                : new DialLogic(startHour, startMinute, targetHour, targetMinute);
            UpdateHands();
        }

        public void AdvanceHour() => Advance(logic.AdvanceHour);

        public void AdvanceMinute() => Advance(logic.AdvanceMinute);

        void Advance(System.Action step)
        {
            if (logic.IsSolved)
                return;
            step();
            AudioService.Play(Sfx.ClockTick);
            UpdateHands();
            if (logic.IsSolved)
            {
                GameSession.Current.State.SetFlag(puzzle.solvedFlag);
                GameSession.Current.Say(solvedText);
            }
        }

        void UpdateHands()
        {
            // Hands turn clockwise about the face's forward axis, as seen from the front.
            float minuteAngle = logic.Minute * 6f;
            float hourAngle = (logic.Hour % 12 + logic.Minute / 60f) * 30f;
            if (hourHand != null) hourHand.localRotation = Quaternion.Euler(0f, 0f, -hourAngle);
            if (minuteHand != null) minuteHand.localRotation = Quaternion.Euler(0f, 0f, -minuteAngle);
        }
    }
}
