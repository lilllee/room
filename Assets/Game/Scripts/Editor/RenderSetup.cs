using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace Workshop.EditorTools
{
    /// <summary>Creates the URP pipeline asset and the room's post-processing profile, and makes them active.</summary>
    public static class RenderSetup
    {
        const string Folder = "Assets/Game/Rendering";
        public const string PipelinePath = Folder + "/Workshop_URP.asset";
        const string RendererPath = Folder + "/Workshop_Renderer.asset";
        public const string ProfilePath = Folder + "/RoomVolume.asset";

        public static void Apply()
        {
            Directory.CreateDirectory(Folder);
            var pipeline = Pipeline();
            GraphicsSettings.defaultRenderPipeline = pipeline;
            for (int level = 0; level < QualitySettings.names.Length; level++)
            {
                QualitySettings.SetQualityLevel(level, applyExpensiveChanges: false);
                QualitySettings.renderPipeline = pipeline;
            }
            Profile();
            AssetDatabase.SaveAssets();
            Debug.Log("[Render] URP pipeline and room volume applied.");
        }

        static UniversalRenderPipelineAsset Pipeline()
        {
            var pipeline = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(PipelinePath);
            if (pipeline == null)
            {
                var rendererData = ScriptableObject.CreateInstance<UniversalRendererData>();
                AssetDatabase.CreateAsset(rendererData, RendererPath);
                pipeline = UniversalRenderPipelineAsset.Create(rendererData);
                AssetDatabase.CreateAsset(pipeline, PipelinePath);
            }

            pipeline.supportsHDR = true;
            pipeline.msaaSampleCount = 4;
            pipeline.shadowDistance = 14f;
            pipeline.shadowCascadeCount = 2;

            var so = new SerializedObject(pipeline);
            Set(so, "m_AdditionalLightsRenderingMode", 1);          // per pixel
            Set(so, "m_AdditionalLightsPerObjectLimit", 8);
            Set(so, "m_AdditionalLightShadowsSupported", true);
            // Room01's five shadow-casting lights need 15 maps (a point light takes six); 4096² holds them all at the
            // High tier (1024²). In 2048² URP halves every map and thin casters near their receivers (the clock hands
            // and bezel on the dial) throw stair-stepped shadows.
            Set(so, "m_AdditionalLightsShadowmapResolution", 4096);
            Set(so, "m_MainLightShadowsSupported", true);
            Set(so, "m_SoftShadowsSupported", true);
            Set(so, "m_SoftShadowQuality", (int)SoftShadowQuality.High);
            // The room's reflection probe (RoomBuilder) spans the interior: box projection puts each reflection on the
            // wall it comes from instead of at infinity. A player build re-derives the variant filter from this setting;
            // clearing the filter a build saved while it was off keeps the editor's captures from stripping the variant.
            Set(so, "m_ReflectionProbeBoxProjection", true);
            Set(so, "m_PrefilterReflectionProbeBoxProjection", false);
            so.ApplyModifiedPropertiesWithoutUndo();
            EditorUtility.SetDirty(pipeline);
            return pipeline;
        }

        static void Set(SerializedObject so, string property, int value)
        {
            var p = so.FindProperty(property);
            if (p == null) Debug.LogWarning($"[Render] URP asset has no '{property}'");
            else p.intValue = value;
        }

        static void Set(SerializedObject so, string property, bool value)
        {
            var p = so.FindProperty(property);
            if (p == null) Debug.LogWarning($"[Render] URP asset has no '{property}'");
            else p.boolValue = value;
        }

        public static VolumeProfile Profile()
        {
            var profile = AssetDatabase.LoadAssetAtPath<VolumeProfile>(ProfilePath);
            if (profile == null)
            {
                Directory.CreateDirectory(Folder);
                AssetDatabase.Refresh();
                profile = ScriptableObject.CreateInstance<VolumeProfile>();
                AssetDatabase.CreateAsset(profile, ProfilePath);
            }

            var tonemap = Get<Tonemapping>(profile);
            tonemap.mode.Override(TonemappingMode.ACES);

            var bloom = Get<Bloom>(profile);
            bloom.threshold.Override(1.1f);
            bloom.intensity.Override(0.4f);
            bloom.scatter.Override(0.6f);

            var vignette = Get<Vignette>(profile);
            vignette.intensity.Override(0.3f);
            vignette.smoothness.Override(0.45f);

            var color = Get<ColorAdjustments>(profile);
            color.postExposure.Override(0.35f);
            color.colorFilter.Override(new Color(1f, 0.95f, 0.88f));
            color.contrast.Override(8f);
            color.saturation.Override(-8f);

            var grain = Get<FilmGrain>(profile);
            grain.type.Override(FilmGrainLookup.Thin1);
            grain.intensity.Override(0.18f);

            EditorUtility.SetDirty(profile);
            return profile;
        }

        static T Get<T>(VolumeProfile profile) where T : VolumeComponent
        {
            if (profile.TryGet(out T component))
                return component;
            component = profile.Add<T>(overrides: true);
            component.name = typeof(T).Name;
            AssetDatabase.AddObjectToAsset(component, profile);
            return component;
        }
    }
}
