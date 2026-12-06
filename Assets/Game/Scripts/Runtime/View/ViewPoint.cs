using UnityEngine;

namespace Workshop.View
{
    /// <summary>A fixed camera pose. Walls link left and right; close-ups link back to their wall.</summary>
    public sealed class ViewPoint : MonoBehaviour
    {
        public string id;
        public string parentId;
        public string leftId;
        public string rightId;
        public float fov = 50f;

        public bool IsWall => string.IsNullOrEmpty(parentId);
    }
}
