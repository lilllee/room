using UnityEngine;

namespace Workshop.Interaction
{
    /// <summary>Shows its targets only while the flags allow it, at load and whenever a flag is set.</summary>
    public sealed class FlagVisibility : MonoBehaviour
    {
        public string showWhen;
        public string hideWhen;
        public GameObject[] targets;

        void Start()
        {
            GameSession.Current.State.FlagSet += OnFlagSet;
            Apply();
        }

        void OnDestroy()
        {
            if (GameSession.Current != null)
                GameSession.Current.State.FlagSet -= OnFlagSet;
        }

        void OnFlagSet(string _) => Apply();

        void Apply()
        {
            var state = GameSession.Current.State;
            bool visible = (string.IsNullOrEmpty(showWhen) || state.HasFlag(showWhen))
                && (string.IsNullOrEmpty(hideWhen) || !state.HasFlag(hideWhen));
            foreach (var target in targets)
                target.SetActive(visible);
        }
    }
}
