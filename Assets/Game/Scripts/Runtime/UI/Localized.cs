using UnityEngine.Localization;
using UnityEngine.UIElements;

namespace Workshop.UI
{
    public static class Localized
    {
        /// <summary>Sets an element's text from a localized string, now if it is loaded or as soon as it is.</summary>
        public static void Bind(TextElement element, LocalizedString text, params object[] args)
        {
            if (text == null || text.IsEmpty)
            {
                element.text = string.Empty;
                return;
            }
            var operation = args.Length > 0 ? text.GetLocalizedStringAsync(args) : text.GetLocalizedStringAsync();
            if (operation.IsDone)
                element.text = operation.Result;
            else
                operation.Completed += done => element.text = done.Result;
        }

        public static void Bind(TextElement element, string key) => Bind(element, Texts.Get(key));
    }
}
