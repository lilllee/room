using NUnit.Framework;
using UnityEngine;
using Workshop.Core;

namespace Workshop.Tests
{
    public class SettingsDataTests
    {
        [TestCase(3840, 2160, 2560, 1440)]
        [TestCase(2560, 1440, 1920, 1080)]
        [TestCase(1920, 1080, 1600, 900)]
        [TestCase(1920, 1200, 1600, 900)]
        [TestCase(1440, 900, 1024, 576)]
        [TestCase(800, 600, 680, 382)]
        public void DefaultWindow_Is16By9_AndFitsInsideTheDisplay(int displayWidth, int displayHeight, int width, int height)
        {
            Assert.AreEqual(new Vector2Int(width, height), SettingsData.DefaultWindow(displayWidth, displayHeight));
        }
    }
}
