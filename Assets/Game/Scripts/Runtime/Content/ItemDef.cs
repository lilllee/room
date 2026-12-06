using UnityEngine;
using UnityEngine.Localization;

namespace Workshop.Content
{
    [CreateAssetMenu(menuName = "Workshop/Item")]
    public sealed class ItemDef : ScriptableObject
    {
        public string id;
        public LocalizedString displayName = new();
        public LocalizedString description = new();
        /// <summary>Body text for notes; empty for ordinary items.</summary>
        public LocalizedString readText = new();
        public Sprite icon;

        public bool IsNote => !readText.IsEmpty;
    }
}
