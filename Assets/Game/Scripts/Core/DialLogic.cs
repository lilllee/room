namespace Workshop.Core
{
    /// <summary>A clock face whose hands are advanced independently: hours 1..12, minutes in 5-minute steps.</summary>
    public sealed class DialLogic
    {
        public const int MinuteStep = 5;

        readonly int targetHour;
        readonly int targetMinute;

        public DialLogic(int startHour, int startMinute, int targetHour, int targetMinute)
        {
            Hour = startHour;
            Minute = startMinute;
            this.targetHour = targetHour;
            this.targetMinute = targetMinute;
        }

        public int Hour { get; private set; }
        public int Minute { get; private set; }
        public bool IsSolved => Hour == targetHour && Minute == targetMinute;

        public void AdvanceHour()
        {
            if (!IsSolved)
                Hour = Hour % 12 + 1;
        }

        public void AdvanceMinute()
        {
            if (!IsSolved)
                Minute = (Minute + MinuteStep) % 60;
        }
    }
}
