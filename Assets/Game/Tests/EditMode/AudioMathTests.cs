using NUnit.Framework;
using Workshop.Core;

namespace Workshop.Tests
{
    public class AudioMathTests
    {
        [Test]
        public void Settings_VolumeZero_MapsToMinus80dB() => Assert.AreEqual(-80f, AudioMath.LinearToDb(0f));

        [Test]
        public void FullVolume_IsZeroDb() => Assert.AreEqual(0f, AudioMath.LinearToDb(1f), 1e-4f);

        [Test]
        public void HalfVolume_IsAboutMinus6Db() => Assert.AreEqual(-6.02f, AudioMath.LinearToDb(0.5f), 0.01f);

        [Test]
        public void TinyVolume_NeverBelowMinus80() => Assert.AreEqual(-80f, AudioMath.LinearToDb(1e-9f));
    }
}
