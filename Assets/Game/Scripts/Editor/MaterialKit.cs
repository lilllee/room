using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace Workshop.EditorTools
{
    /// <summary>
    /// Builds the URP materials in Assets/Game/Art/Materials from tools/blender/kit/materials.json, the same table
    /// Blender reads, so a model's material slot (named like a table entry) looks identical in both.
    /// </summary>
    public static class MaterialKit
    {
        public const string DefaultTablePath = "tools/blender/kit/materials.json";
        public const string DefaultKitDir = "Assets/Game/Art/Textures/kit";
        public const string DefaultMaterialsDir = "Assets/Game/Art/Materials";
        const string ClueTextureDir = "Assets/Game/Art/Textures";
        const string LitShader = "Universal Render Pipeline/Lit";
        /// <summary>URP Lit's forward pass under a dust film (Assets/Game/Art/Shaders/DustyGlass.shader), for an entry
        /// marked <see cref="Entry.dust_film"/>.</summary>
        public const string DustyGlassShader = "Workshop/DustyGlass";

        [Serializable]
        public class Entry
        {
            public string name;
            public float[] color;
            public float metallic;
            public float smoothness;
            /// <summary>True: albedo (smoothness in alpha) and normal come from kit/&lt;name&gt;_albedo.png and _normal.png.</summary>
            public bool maps;
            /// <summary>All zero means no emission.</summary>
            public float[] emission;
            public bool shadows;
            public bool transparent;
            /// <summary>A transparent entry's coverage (0..1], required there. Glass: the share of its diffuse light (the
            /// highlight keeps full strength). Decal: a factor on the baked albedo's alpha.</summary>
            public float alpha;
            /// <summary>True: laid over another surface (grime, wear, stains), its baked albedo's alpha is coverage. Must
            /// be transparent with maps; a transparent entry without it is glass. Absent means false.</summary>
            public bool decal;
            /// <summary>A texture in Art/Textures (without .png): a clue texture, or kit/&lt;name&gt; for an emission map
            /// tools/blender/kit/bake.py writes; or empty.</summary>
            public string texture;
            public bool cutout;
            /// <summary>True: the texture is also the emission map, so a lit symbol glows in its own outline and the
            /// doorway's daylight (dawn_doorway, on a black base) fades up from its threshold.</summary>
            public bool emission_map;
            /// <summary>Kit normal map shared by an entry without maps (kit/&lt;normal&gt;_normal.png), or empty.</summary>
            public string normal;
            /// <summary>True: surfaces in this material take no shadows (URP Lit's _RECEIVE_SHADOWS_OFF). For the clock
            /// faces, which room lights graze, so a shadow-map texel smears across the clue. Absent means false.</summary>
            public bool receive_shadows_off;
            /// <summary>True (glass only): its alpha is a film of soot and dust seen face-on. Seen at an angle theta the
            /// film stops 1 - (1 - alpha)^(1/cos theta) of the light, and the glass passes less by Fresnel, so a round jar's
            /// walls thicken toward its outline, where they are seen edge-on (shader <see cref="DustyGlassShader"/>).
            /// Absent means false.</summary>
            public bool dust_film;

            public bool Emissive => emission != null && emission.Any(c => c > 0f);
        }

        [Serializable]
        class Table { public Entry[] materials; }

        static string ProjectRoot => Directory.GetParent(Application.dataPath).FullName;

        /// <summary>Absolute path of tools/blender/kit/materials.json.</summary>
        public static string TablePath => Path.Combine(ProjectRoot, DefaultTablePath);

        public static IReadOnlyDictionary<string, Entry> Load() => Load(TablePath);

        public static IReadOnlyDictionary<string, Entry> Load(string tablePath) =>
            JsonUtility.FromJson<Table>(File.ReadAllText(tablePath)).materials.ToDictionary(e => e.name);

        public static bool CastsShadows(string materialName) =>
            !Load().TryGetValue(materialName, out var entry) || entry.shadows;

        /// <summary>Batch entry point: rewrites every material from the table.</summary>
        public static void Apply() => Apply(TablePath, DefaultKitDir, DefaultMaterialsDir);

        public static void Apply(string tablePath, string kitDir, string materialsDir)
        {
            var entries = Load(tablePath).Values.ToArray();
            // The whole table first: a bad entry must not leave the kit half rewritten.
            var problems = entries.SelectMany(Problems).ToArray();
            if (problems.Length > 0)
                throw new InvalidOperationException($"{tablePath}: {string.Join("; ", problems)}");
            Directory.CreateDirectory(materialsDir);
            foreach (var entry in entries)
                Write(entry, kitDir, materialsDir);
            AssetDatabase.SaveAssets();
        }

        static IEnumerable<string> Problems(Entry e)
        {
            // Write reads three channels of each.
            if (e.color == null || e.color.Length != 3)
                yield return $"'{e.name}': a colour of three channels, got {Channels(e.color)}";
            if (e.emission == null || e.emission.Length != 3)
                yield return $"'{e.name}': an emission of three channels (all zero for none), got {Channels(e.emission)}";
            if (e.transparent && !(e.alpha > 0f && e.alpha <= 1f))
                yield return $"'{e.name}': a transparent entry needs an alpha in (0, 1], got {e.alpha}";
            if (e.decal && !(e.transparent && e.maps))
                yield return $"'{e.name}': a decal is transparent with maps";
            if (e.dust_film && !(e.transparent && !e.decal))
                yield return $"'{e.name}': a dust film lies on glass (transparent, not a decal)";
            if (e.dust_film && Shader.Find(DustyGlassShader) == null)
                yield return $"'{e.name}': its shader {DustyGlassShader} was not found";
        }

        static string Channels(float[] values) => values == null ? "none" : $"[{string.Join(", ", values)}]";

        static void Write(Entry e, string kitDir, string materialsDir)
        {
            string path = $"{materialsDir}/{e.name}.mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            bool isNew = mat == null;
            var shader = Shader.Find(e.dust_film ? DustyGlassShader : LitShader);
            if (isNew)
                mat = new Material(shader);
            else if (mat.shader != shader)
                mat.shader = shader;     // same properties: everything below rewrites them

            var rgb = e.color;
            float alpha = e.transparent ? e.alpha : 1f;
            mat.SetColor("_BaseColor", new Color(rgb[0], rgb[1], rgb[2], alpha));
            mat.SetFloat("_Metallic", e.metallic);
            mat.SetTexture("_MetallicGlossMap", null);
            mat.SetFloat("_Smoothness", e.smoothness);
            mat.SetFloat("_SmoothnessTextureChannel", 0f);
            mat.SetTexture("_BaseMap", null);
            mat.SetTextureScale("_BaseMap", Vector2.one);
            mat.SetTexture("_EmissionMap", null);

            var albedo = e.maps ? LoadKitMap($"{kitDir}/{e.name}_albedo.png", false) : null;
            if (albedo != null)
            {
                mat.SetTexture("_BaseMap", albedo);
                mat.SetColor("_BaseColor", new Color(1f, 1f, 1f, alpha)); // the baked albedo already carries the colour
                // A transparent surface's albedo alpha is its coverage, so its smoothness stays the table's.
                if (!e.transparent)
                {
                    mat.SetFloat("_SmoothnessTextureChannel", 1f);
                    mat.SetFloat("_Smoothness", 1f); // URP multiplies albedo alpha by this; the bake carries the table value.
                }
            }
            else if (!e.maps && !string.IsNullOrEmpty(e.texture))
            {
                var clue = ArtKit.Tex(e.texture);
                mat.SetTexture("_BaseMap", clue);
                if (e.emission_map)
                    mat.SetTexture("_EmissionMap", clue);
            }

            // URP Lit reads smoothness from the albedo alpha only under this keyword; without it, _Smoothness (1).
            SetKeyword(mat, "_SMOOTHNESS_TEXTURE_ALBEDO_CHANNEL_A", albedo != null && !e.transparent);

            string normalName = e.maps ? e.name : e.normal;
            var normal = string.IsNullOrEmpty(normalName) ? null : LoadKitMap($"{kitDir}/{normalName}_normal.png", true);
            mat.SetTexture("_BumpMap", normal);
            if (normal != null) mat.EnableKeyword("_NORMALMAP"); else mat.DisableKeyword("_NORMALMAP");

            SetCutout(mat, e.cutout);
            SetTransparent(mat, e.transparent, e.decal);
            // A light-giving surface takes no shadow: its light sits in or behind it.
            bool receivesNone = e.receive_shadows_off || e.Emissive;
            mat.SetFloat("_ReceiveShadows", receivesNone ? 0f : 1f);
            SetKeyword(mat, "_RECEIVE_SHADOWS_OFF", receivesNone);

            // Emission stays enabled (black when none) so hover highlights and lamps can light it. URP keeps
            // _EMISSION only while a GI emissive flag is set (BaseShaderGUI.SetMaterialKeywords); RealtimeEmissive
            // keeps it without putting any emission into baked lighting.
            var glow = new Color(e.emission[0], e.emission[1], e.emission[2]);
            mat.EnableKeyword("_EMISSION");
            mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
            mat.SetColor("_EmissionColor", glow);

            // Unity runs URP Lit's validation whenever it loads a material; saving its result here means later
            // loads change nothing (and it mirrors _BaseMap and _BaseColor into the legacy _MainTex and _Color).
            ValidateLikeUnity(mat);

            if (isNew)
                AssetDatabase.CreateAsset(mat, path);
            EditorUtility.SetDirty(mat);
        }

        static void SetKeyword(Material mat, string keyword, bool on)
        {
            if (on) mat.EnableKeyword(keyword); else mat.DisableKeyword(keyword);
        }

        static readonly Type LitShaderGui = AppDomain.CurrentDomain.GetAssemblies()
            .Select(a => a.GetType("UnityEditor.Rendering.Universal.ShaderGUI.LitShader", false))
            .FirstOrDefault(t => t != null);

        /// <summary>URP Lit's ShaderGUI.ValidateMaterial, the pass Unity applies to a material on every load.</summary>
        static void ValidateLikeUnity(Material mat)
        {
            if (LitShaderGui == null)
                throw new InvalidOperationException("URP Lit's ShaderGUI (UnityEditor.Rendering.Universal.ShaderGUI.LitShader) was not found");
            ((ShaderGUI)Activator.CreateInstance(LitShaderGui, true)).ValidateMaterial(mat);
        }

        static void SetCutout(Material mat, bool cutout)
        {
            mat.SetFloat("_AlphaClip", cutout ? 1f : 0f);
            mat.SetFloat("_Cutoff", 0.5f);
            if (cutout) mat.EnableKeyword("_ALPHATEST_ON"); else mat.DisableKeyword("_ALPHATEST_ON");
        }

        /// <summary>Alpha blending. Glass keeps URP's "preserve specular" (its highlight is not scaled by alpha); a decal
        /// does not, so its highlight fades with its coverage and its transparent margin changes nothing. A decal draws
        /// one queue step before other transparents: sorted by distance, a wall-sized decal could come after the glass in
        /// front of it (which writes no depth) and paint over it.</summary>
        static void SetTransparent(Material mat, bool transparent, bool decal)
        {
            mat.SetFloat("_Surface", transparent ? 1f : 0f);
            mat.SetFloat("_Blend", 0f);
            mat.SetFloat("_BlendModePreserveSpecular", transparent && decal ? 0f : 1f);
            mat.SetFloat("_SrcBlend", transparent ? (float)UnityEngine.Rendering.BlendMode.SrcAlpha : 1f);
            mat.SetFloat("_DstBlend", transparent ? (float)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha : 0f);
            mat.SetFloat("_ZWrite", transparent ? 0f : 1f);
            mat.SetOverrideTag("RenderType", transparent ? "Transparent" : "Opaque");
            if (transparent) mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT"); else mat.DisableKeyword("_SURFACE_TYPE_TRANSPARENT");
            // URP's validation sets the queue from the surface type plus _QueueOffset, so the offset is what keeps.
            int offset = transparent && decal ? -1 : 0;
            mat.SetFloat("_QueueOffset", offset);
            mat.renderQueue = transparent ? (int)UnityEngine.Rendering.RenderQueue.Transparent + offset
                : mat.GetFloat("_AlphaClip") > 0f ? (int)UnityEngine.Rendering.RenderQueue.AlphaTest : -1;
        }

        /// <summary>Loads a kit map and fixes its import settings; null when the file does not exist yet.</summary>
        static Texture2D LoadKitMap(string path, bool isNormal)
        {
            if (!File.Exists(path))
                return null;
            AssetDatabase.ImportAsset(path);
            var importer = (TextureImporter)AssetImporter.GetAtPath(path);
            var wanted = isNormal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            if (importer.textureType != wanted || (!isNormal && importer.alphaIsTransparency))
            {
                importer.textureType = wanted;
                if (!isNormal)
                {
                    importer.sRGBTexture = true;
                    importer.alphaSource = TextureImporterAlphaSource.FromInput;
                    importer.alphaIsTransparency = false;
                }
                importer.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }
    }
}
