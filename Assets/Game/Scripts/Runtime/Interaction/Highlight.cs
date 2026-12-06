using UnityEngine;

namespace Workshop.Interaction
{
    /// <summary>Brightens an object's renderers while the pointer is over it.</summary>
    public sealed class Highlight : MonoBehaviour
    {
        static readonly int EmissionColor = Shader.PropertyToID("_EmissionColor");
        static readonly Color Boost = new(0.15f, 0.12f, 0.08f);

        Renderer[] renderers;
        MaterialPropertyBlock block;

        void Awake()
        {
            renderers = GetComponentsInChildren<Renderer>();
            block = new MaterialPropertyBlock();
        }

        public void Set(bool on)
        {
            foreach (var r in renderers)
            {
                if (r == null || r.sharedMaterial == null || !r.sharedMaterial.HasProperty(EmissionColor))
                    continue;
                Color baseColor = r.sharedMaterial.GetColor(EmissionColor);
                r.GetPropertyBlock(block);
                block.SetColor(EmissionColor, on ? baseColor + Boost : baseColor);
                r.SetPropertyBlock(block);
            }
        }
    }
}
