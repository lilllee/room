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

        /// <summary>The most a channel (0..255) of a new backdrop may differ from the one on disk for it to count as the
        /// same picture. Two renders of the same room can differ by a level on a few pixels (measured: 1 level on 2 of
        /// 129,600 pixels against the committed file); within this the committed PNG is kept, so BuildAll leaves no
        /// binary churn. A real change to the room moves its pixels much further.</summary>
        public const int SameWithin = 3;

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
            bool wrote = WriteUnlessSame(BackgroundPath, image);
            Object.DestroyImmediate(image);
            Debug.Log(wrote ? $"[Title] {BackgroundPath} rewritten." : $"[Title] {BackgroundPath} kept: the same picture within {SameWithin} levels.");
            AssetDatabase.ImportAsset(BackgroundPath);
            var importer = (TextureImporter)AssetImporter.GetAtPath(BackgroundPath);
            importer.mipmapEnabled = false;
            importer.wrapMode = TextureWrapMode.Clamp;
            importer.npotScale = TextureImporterNPOTScale.None;
            importer.SaveAndReimport();
        }

        /// <summary>Writes <paramref name="image"/> as a PNG at <paramref name="path"/> unless the file there already shows
        /// the same picture: the same size and every channel within <see cref="SameWithin"/> levels. True when it wrote.</summary>
        public static bool WriteUnlessSame(string path, Texture2D image)
        {
            if (File.Exists(path))
            {
                var old = new Texture2D(2, 2);
                try
                {
                    if (old.LoadImage(File.ReadAllBytes(path)) && Same(old, image))
                        return false;
                }
                finally
                {
                    Object.DestroyImmediate(old);
                }
            }
            File.WriteAllBytes(path, image.EncodeToPNG());
            return true;
        }

        static bool Same(Texture2D a, Texture2D b)
        {
            if (a.width != b.width || a.height != b.height)
                return false;
            var pa = a.GetPixels32();
            var pb = b.GetPixels32();
            for (int i = 0; i < pa.Length; i++)
                if (Mathf.Abs(pa[i].r - pb[i].r) > SameWithin || Mathf.Abs(pa[i].g - pb[i].g) > SameWithin ||
                    Mathf.Abs(pa[i].b - pb[i].b) > SameWithin)
                    return false;
            return true;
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
