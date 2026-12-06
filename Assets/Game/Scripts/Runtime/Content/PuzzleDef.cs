using UnityEngine;
using UnityEngine.Localization;

namespace Workshop.Content
{
    [CreateAssetMenu(menuName = "Workshop/Puzzle")]
    public sealed class PuzzleDef : ScriptableObject
    {
        public string id;
        public string solvedFlag;
        /// <summary>Three hints, from a nudge to the full answer.</summary>
        public LocalizedString[] hints = new LocalizedString[3];
    }
}
