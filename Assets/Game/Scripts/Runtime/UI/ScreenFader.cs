using System.Collections;
using UnityEngine;
using UnityEngine.UIElements;
using Workshop.View;

namespace Workshop.UI
{
    /// <summary>A black overlay used for wall-to-wall turns and scene changes.</summary>
    public sealed class ScreenFader : IFader
    {
        readonly VisualElement overlay;

        public ScreenFader(VisualElement overlay) => this.overlay = overlay;

        public IEnumerator FadeOut(float seconds) => Fade(0f, 1f, seconds);
        public IEnumerator FadeIn(float seconds) => Fade(1f, 0f, seconds);

        IEnumerator Fade(float from, float to, float seconds)
        {
            for (float t = 0; t < seconds; t += Time.unscaledDeltaTime)
            {
                overlay.style.opacity = Mathf.Lerp(from, to, Mathf.SmoothStep(0f, 1f, t / seconds));
                yield return null;
            }
            overlay.style.opacity = to;
        }
    }
}
