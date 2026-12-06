using System;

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
    }
}
