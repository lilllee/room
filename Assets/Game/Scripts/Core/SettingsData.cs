using System;
using UnityEngine;

namespace Workshop.Core
{
    [Serializable]
    public sealed class SettingsData
    {
        /// <summary>0 means "use the display's current resolution".</summary>
        public int width;
        public int height;
        public bool fullscreen = true;
        public float master = 0.8f;
        public float sfx = 1f;
        public float music = 0.7f;
        public string locale = "ko";

        static readonly Vector2Int[] WindowSizes =
        {
            new(2560, 1440), new(1920, 1080), new(1600, 900), new(1280, 720), new(1024, 576),
        };

        /// <summary>
        /// The window used when fullscreen is turned off without a chosen resolution: the largest common 16:9 size
        /// inside 85% of the display, so its title bar and edges stay on screen.
        /// </summary>
        public static Vector2Int DefaultWindow(int displayWidth, int displayHeight)
        {
            int maxWidth = displayWidth * 85 / 100;
            int maxHeight = displayHeight * 85 / 100;
            foreach (var size in WindowSizes)
                if (size.x <= maxWidth && size.y <= maxHeight)
                    return size;
            int width = Math.Min(maxWidth, maxHeight * 16 / 9);
            return new Vector2Int(width, width * 9 / 16);
        }
    }
}
