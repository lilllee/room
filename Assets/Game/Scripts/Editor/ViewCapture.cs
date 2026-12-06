using System;
using System.IO;
using System.Linq;
using UnityEditor.SceneManagement;
using UnityEngine;
using Workshop.Puzzles;
using Workshop.View;

namespace Workshop.EditorTools
{
    /// <summary>Renders every view of the room scene to PNG, for reviewing the generated art without opening the editor,
    /// then the tune shot: <see cref="TuneShot"/>.png, the desk close-up as the music box plays, with the crank inserted
    /// and the tune's first symbol lit by MusicBoxDisplay itself. Every run writes it; nothing is saved to the scene.</summary>
    public static class ViewCapture
    {
        public const string TuneShot = "zoom_desk_tune";
        const string TuneView = "zoom_desk";

        /// <summary>Batch entry point. Env: WORKSHOP_CAPTURE_DIR (default Logs/captures), WORKSHOP_CAPTURE_SIZE (e.g. 2560x1080).</summary>
        public static void CaptureAll()
        {
            string dir = Environment.GetEnvironmentVariable("WORKSHOP_CAPTURE_DIR") ?? "Logs/captures";
            var size = (Environment.GetEnvironmentVariable("WORKSHOP_CAPTURE_SIZE") ?? "1920x1080").Split('x');
            Capture(RoomBuilder.DefaultScenePath, dir, int.Parse(size[0]), int.Parse(size[1]));
        }

        public static void Capture(string scenePath, string outDir, int width, int height)
        {
            EditorSceneManager.OpenScene(scenePath);
            Directory.CreateDirectory(outDir);
            var cam = Camera.main;
            var target = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB)
            {
                antiAliasing = 4,
            };
            var pixels = new Texture2D(width, height, TextureFormat.RGB24, false);

            var viewPoints = UnityEngine.Object.FindObjectsByType<ViewPoint>(FindObjectsSortMode.None).OrderBy(v => v.id).ToList();
            // The first frame after loading renders before lighting state settles; render once and discard it.
            cam.targetTexture = target;
            cam.Render();

            void Shot(ViewPoint view, string name)
            {
                cam.transform.SetPositionAndRotation(view.transform.position, view.transform.rotation);
                cam.fieldOfView = view.fov;
                cam.targetTexture = target;
                cam.Render();
                RenderTexture.active = target;
                pixels.ReadPixels(new Rect(0, 0, width, height), 0, 0);
                pixels.Apply();
                File.WriteAllBytes(Path.Combine(outDir, name + ".png"), pixels.EncodeToPNG());
            }

            foreach (var view in viewPoints)
                Shot(view, view.id);

            var desk = viewPoints.FirstOrDefault(v => v.id == TuneView);
            var display = UnityEngine.Object.FindFirstObjectByType<MusicBoxDisplay>();
            if (desk != null && display != null)
            {
                var crank = display.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == "Crank");
                if (crank != null)
                    crank.gameObject.SetActive(true);
                display.SetLit(Symbols.SafeCode[0], true);
                Shot(desk, TuneShot);
            }

            cam.targetTexture = null;
            RenderTexture.active = null;
            UnityEngine.Object.DestroyImmediate(target);
            UnityEngine.Object.DestroyImmediate(pixels);
            Debug.Log($"[Capture] {outDir}");
        }
    }
}
