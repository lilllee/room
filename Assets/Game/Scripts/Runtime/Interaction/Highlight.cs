using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace Workshop.Interaction
{
    /// <summary>Brightens an object's renderers while the pointer is over it.</summary>
    public sealed class Highlight : MonoBehaviour
    {
        static readonly int EmissionColor = Shader.PropertyToID("_EmissionColor");
        static readonly Color Boost = new(0.15f, 0.12f, 0.08f);

        /// <summary>The object whose renderers light up; defaults to this one (a zoom region points at its prop).</summary>
        public GameObject source;

        Renderer[] renderers;
        MaterialPropertyBlock block;

        void Awake()
        {
            renderers = (source != null ? source : gameObject).GetComponentsInChildren<Renderer>(true);
            block = new MaterialPropertyBlock();
        }

        /// <summary>Leaves these renderers alone, for parts another component lights (the music box symbols).</summary>
        public void Exclude(IEnumerable<Renderer> owned)
        {
            var skip = new HashSet<Renderer>(owned.Where(r => r != null));
            renderers = renderers.Where(r => !skip.Contains(r)).ToArray();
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
