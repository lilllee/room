using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering.Universal;
using UnityEngine.UIElements;
using Workshop.UI;
using Workshop.View;

namespace Workshop.EditorTools
{
    /// <summary>
    /// Builds the title scene. Its backdrop is the room's north wall rendered small, blurred and darkened,
    /// so it always matches the room as it currently looks.
    /// </summary>
    public static class TitleBuilder
    {
        public const string ScenePath = "Assets/Game/Scenes/Title.unity";
        const string BackgroundPath = "Assets/Game/Art/Title/title_bg.png";

        public static void Build()
        {
            RenderBackground();

            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var cam = new GameObject("Main Camera") { tag = "MainCamera" }.AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = Color.black;
            cam.gameObject.AddComponent<UniversalAdditionalCameraData>().renderPostProcessing = false;

            new GameObject("Audio").AddComponent<Workshop.Audio.AudioService>().library = AudioBuilder.Build();

            var ui = new GameObject("TitleUI");
            var document = ui.AddComponent<UIDocument>();
            document.panelSettings = UiAssets.Panel();
            document.visualTreeAsset = UiAssets.Tree(UiAssets.TitlePath);
            var view = ui.AddComponent<TitleView>();
            view.background = AssetDatabase.LoadAssetAtPath<Texture2D>(BackgroundPath);
            view.confirmTree = UiAssets.Tree(UiAssets.ConfirmPath);
            view.settingsTree = UiAssets.Tree(UiAssets.SettingsPath);

            EditorSceneManager.SaveScene(scene, ScenePath);
            EditorBuildSettings.scenes = new[]
            {
                new EditorBuildSettingsScene(ScenePath, true),
                new EditorBuildSettingsScene(RoomBuilder.DefaultScenePath, true),
            };
            AssetDatabase.SaveAssets();
            Debug.Log("[Title] Title scene built; build order Title, Room01.");
        }

        static void RenderBackground()
        {
            const int w = 480, h = 270;
            EditorSceneManager.OpenScene(RoomBuilder.DefaultScenePath);
            var cam = Camera.main;
            var view = Object.FindObjectsByType<ViewPoint>(FindObjectsSortMode.None).First(v => v.id == "wall_n");
            cam.transform.SetPositionAndRotation(view.transform.position, view.transform.rotation);
            cam.fieldOfView = view.fov;

            var target = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { antiAliasing = 4 };
            cam.targetTexture = target;
            cam.Render();
            cam.Render();
            RenderTexture.active = target;
            var image = new Texture2D(w, h, TextureFormat.RGB24, false);
            image.ReadPixels(new Rect(0, 0, w, h), 0, 0);
            cam.targetTexture = null;
            RenderTexture.active = null;
            Object.DestroyImmediate(target);

            var pixels = image.GetPixels();
            for (int pass = 0; pass < 3; pass++)
                pixels = BoxBlur(pixels, w, h, 2);
            for (int i = 0; i < pixels.Length; i++)
            {
                // Darker towards the left, where the menu sits.
                float x = (i % w) / (float)w;
                pixels[i] *= Mathf.Lerp(0.32f, 0.62f, Mathf.SmoothStep(0f, 1f, x));
                pixels[i].a = 1f;
            }
            image.SetPixels(pixels);

            Directory.CreateDirectory(Path.GetDirectoryName(BackgroundPath));
            File.WriteAllBytes(BackgroundPath, image.EncodeToPNG());
            Object.DestroyImmediate(image);
            AssetDatabase.ImportAsset(BackgroundPath);
            var importer = (TextureImporter)AssetImporter.GetAtPath(BackgroundPath);
            importer.mipmapEnabled = false;
            importer.wrapMode = TextureWrapMode.Clamp;
            importer.npotScale = TextureImporterNPOTScale.None;
            importer.SaveAndReimport();
        }

        static Color[] BoxBlur(Color[] src, int w, int h, int radius)
        {
            var tmp = new Color[src.Length];
            var dst = new Color[src.Length];
            for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
            {
                Color sum = default;
                for (int k = -radius; k <= radius; k++)
                    sum += src[y * w + Mathf.Clamp(x + k, 0, w - 1)];
                tmp[y * w + x] = sum / (2 * radius + 1);
            }
            for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
            {
                Color sum = default;
                for (int k = -radius; k <= radius; k++)
                    sum += tmp[Mathf.Clamp(y + k, 0, h - 1) * w + x];
                dst[y * w + x] = sum / (2 * radius + 1);
            }
            return dst;
        }
    }
}
