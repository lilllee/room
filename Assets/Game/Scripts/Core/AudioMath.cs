using System;

namespace Workshop.Core
{
    public static class AudioMath
    {
        public const float SilentDb = -80f;

        /// <summary>Slider position (0..1, linear amplitude) to mixer decibels; 0 is silence (-80 dB).</summary>
        public static float LinearToDb(float linear) =>
            linear <= 0f ? SilentDb : Math.Max(SilentDb, 20f * (float)Math.Log10(linear));
    }
}
