using UnityEngine;

namespace Workshop.Audio
{
    /// <summary>Plays a sound the moment a flag is set (a drawer sliding out, a puzzle clicking into place).</summary>
    public sealed class FlagSound : MonoBehaviour
    {
        public string flag;
        public Sfx sound;

        GameSession session;

        void Start()
        {
            session = GameSession.Current;
            if (session != null)
                session.State.FlagSet += OnFlagSet;
        }

        void OnDestroy()
        {
            if (session != null)
                session.State.FlagSet -= OnFlagSet;
        }

        void OnFlagSet(string set)
        {
            if (set == flag)
                AudioService.Play(sound);
        }
    }
}
