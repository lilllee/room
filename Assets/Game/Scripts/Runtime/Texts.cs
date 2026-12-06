using UnityEngine.Localization;

namespace Workshop
{
    public static class Texts
    {
        public const string Table = "Game";

        public static LocalizedString Get(string key) => new(Table, key);
    }
}
