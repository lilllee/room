using UnityEngine;

namespace Workshop.Audio
{
    /// <summary>The clips the game plays. Replace any clip here to change a sound; nothing else refers to files.</summary>
    [CreateAssetMenu(menuName = "Workshop/Audio Library")]
    public sealed class AudioLibrary : ScriptableObject
    {
        /// <summary>Indexed by <see cref="Sfx"/>.</summary>
        public AudioClip[] effects = new AudioClip[0];
        public AudioClip musicBox;
        public AudioClip ambience;

        public AudioClip Clip(Sfx sfx) => (int)sfx < effects.Length ? effects[(int)sfx] : null;
    }
}
