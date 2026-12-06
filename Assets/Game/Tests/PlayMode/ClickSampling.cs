using System.Collections.Generic;
using UnityEngine;

namespace Workshop.Tests
{
    /// <summary>Where a player would aim to click a collider; shared by the playthrough and view-reach tests.</summary>
    public static class ClickSampling
    {
        /// <summary>
        /// Points spread over the collider itself, the way a player aims at whatever part is visible: a box is sampled
        /// along its own axes, so a thin rotated part (a clock hand partly under the other hand) still gets its tip tried.
        /// </summary>
        public static IEnumerable<Vector3> SamplePoints(Collider collider)
        {
            if (collider is BoxCollider box)
            {
                foreach (var offset in SamplePattern)
                    yield return box.transform.TransformPoint(box.center + Vector3.Scale(box.size * 0.45f, offset));
                yield break;
            }
            var b = collider.bounds;
            foreach (var offset in SamplePattern)
                yield return b.center + Vector3.Scale(b.extents * 0.7f, offset);
        }

        static readonly Vector3[] SamplePattern =
        {
            Vector3.zero,
            new(-1, 0, 0), new(1, 0, 0), new(0, -1, 0), new(0, 1, 0),
            new(0, 0, -1), new(0, 0, 1), new(-1, -1, -1), new(1, 1, -1),
        };
    }
}
