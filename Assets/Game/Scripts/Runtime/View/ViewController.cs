using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace Workshop.View
{
    /// <summary>Moves the single room camera between views: a fade between walls, a glide into close-ups.</summary>
    public sealed class ViewController : MonoBehaviour
    {
        public const float FadeSeconds = 0.25f;
        public const float GlideSeconds = 0.4f;

        public Camera cam;
        public string startView = "wall_n";

        readonly Dictionary<string, ViewPoint> views = new();

        public IFader Fader { get; set; }
        public string CurrentId { get; private set; }
        public ViewPoint Current => CurrentId != null && views.TryGetValue(CurrentId, out var v) ? v : null;
        public bool IsTransitioning { get; private set; }

        public event Action<ViewPoint> Changed;

        void Start()
        {
            foreach (var view in FindObjectsByType<ViewPoint>(FindObjectsSortMode.None))
                views[view.id] = view;
            CurrentId = startView;
            Snap(views[startView]);
            Changed?.Invoke(Current);
        }

        public void TurnLeft() => GoTo(Current?.leftId);
        public void TurnRight() => GoTo(Current?.rightId);
        public void Back() => GoTo(Current?.parentId);

        public void GoTo(string id)
        {
            if (IsTransitioning || string.IsNullOrEmpty(id) || id == CurrentId || !views.TryGetValue(id, out var target))
                return;

            bool wallToWall = Current.IsWall && target.IsWall;
            CurrentId = id;
            Changed?.Invoke(target);

            if (wallToWall && Fader == null)
                Snap(target);
            else
                StartCoroutine(wallToWall ? FadeTo(target) : GlideTo(target));
        }

        IEnumerator FadeTo(ViewPoint target)
        {
            IsTransitioning = true;
            yield return Fader.FadeOut(FadeSeconds);
            Snap(target);
            yield return Fader.FadeIn(FadeSeconds);
            IsTransitioning = false;
        }

        IEnumerator GlideTo(ViewPoint target)
        {
            IsTransitioning = true;
            var t = cam.transform;
            Vector3 fromPos = t.position;
            Quaternion fromRot = t.rotation;
            float fromFov = cam.fieldOfView;
            for (float elapsed = 0; elapsed < GlideSeconds; elapsed += Time.deltaTime)
            {
                float k = Mathf.SmoothStep(0f, 1f, elapsed / GlideSeconds);
                t.SetPositionAndRotation(
                    Vector3.Lerp(fromPos, target.transform.position, k),
                    Quaternion.Slerp(fromRot, target.transform.rotation, k));
                cam.fieldOfView = Mathf.Lerp(fromFov, target.fov, k);
                yield return null;
            }
            Snap(target);
            IsTransitioning = false;
        }

        void Snap(ViewPoint view)
        {
            cam.transform.SetPositionAndRotation(view.transform.position, view.transform.rotation);
            cam.fieldOfView = view.fov;
        }
    }
}
