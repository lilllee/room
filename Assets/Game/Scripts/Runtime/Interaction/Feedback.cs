using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using Workshop.Audio;

namespace Workshop.Interaction
{
    public static class Feedback
    {
        const float Duration = 0.3f;
        const float Amplitude = 0.012f;

        /// <summary>Where each shaking object rests, so a shake that starts mid-shake returns to the true spot.</summary>
        static readonly Dictionary<Transform, (Vector3 rest, MonoBehaviour owner, Coroutine run)> Shaking = new();

        /// <summary>A short horizontal rattle and the "wrong" sound, used for every wrong answer.</summary>
        public static void Shake(MonoBehaviour target)
        {
            AudioService.Play(Sfx.Wrong);
            if (!target.isActiveAndEnabled)
                return;
            var transform = target.transform;
            Vector3 rest = transform.localPosition;
            if (Shaking.TryGetValue(transform, out var running))
            {
                rest = running.rest;
                if (running.owner != null && running.run != null)
                    running.owner.StopCoroutine(running.run);
            }
            Shaking[transform] = (rest, target, target.StartCoroutine(ShakeRoutine(transform, rest)));
        }

        static IEnumerator ShakeRoutine(Transform transform, Vector3 rest)
        {
            for (float t = 0; t < Duration; t += Time.deltaTime)
            {
                if (transform == null)
                    yield break;
                float falloff = 1f - t / Duration;
                transform.localPosition = rest + Vector3.right * (Mathf.Sin(t * 70f) * Amplitude * falloff);
                yield return null;
            }
            transform.localPosition = rest;
            Shaking.Remove(transform);
        }
    }
}
