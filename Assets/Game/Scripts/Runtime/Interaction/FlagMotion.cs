using System.Collections;
using UnityEngine;

namespace Workshop.Interaction
{
    /// <summary>Opens a part (drawer, door, panel) when a flag is set: snaps open on load, eases open live.</summary>
    public sealed class FlagMotion : MonoBehaviour
    {
        public string flag;
        public Transform target;
        public Vector3 openOffset;
        public Vector3 openEuler;
        public float duration = 0.5f;

        Vector3 closedPosition;
        Quaternion closedRotation;

        void Start()
        {
            closedPosition = target.localPosition;
            closedRotation = target.localRotation;
            var state = GameSession.Current.State;
            state.FlagSet += OnFlagSet;
            if (state.HasFlag(flag))
                Pose(1f);
        }

        void OnDestroy()
        {
            if (GameSession.Current != null)
                GameSession.Current.State.FlagSet -= OnFlagSet;
        }

        void OnFlagSet(string set)
        {
            if (set == flag && isActiveAndEnabled)
                StartCoroutine(Open());
        }

        IEnumerator Open()
        {
            for (float t = 0; t < duration; t += Time.deltaTime)
            {
                Pose(Mathf.SmoothStep(0f, 1f, t / duration));
                yield return null;
            }
            Pose(1f);
        }

        void Pose(float k)
        {
            target.localPosition = closedPosition + openOffset * k;
            target.localRotation = closedRotation * Quaternion.Euler(openEuler * k);
        }
    }
}
