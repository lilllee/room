using Workshop.Audio;
using System.Collections;
using UnityEngine;

namespace Workshop.Interaction
{
    public static class Feedback
    {
        const float Duration = 0.3f;
        const float Amplitude = 0.012f;

        /// <summary>A short horizontal rattle and the "wrong" sound, used for every wrong answer.</summary>
        public static void Shake(MonoBehaviour target)
        {
            AudioService.Play(Sfx.Wrong);
            if (target.isActiveAndEnabled)
                target.StartCoroutine(ShakeRoutine(target.transform));
        }

        static IEnumerator ShakeRoutine(Transform transform)
        {
            Vector3 origin = transform.localPosition;
            for (float t = 0; t < Duration; t += Time.deltaTime)
            {
                float falloff = 1f - t / Duration;
                transform.localPosition = origin + Vector3.right * (Mathf.Sin(t * 70f) * Amplitude * falloff);
                yield return null;
            }
            transform.localPosition = origin;
        }
    }
}
