using System.Collections;

namespace Workshop.View
{
    public interface IFader
    {
        IEnumerator FadeOut(float seconds);
        IEnumerator FadeIn(float seconds);
    }
}
