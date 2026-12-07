using System;
using System.IO;
using System.Linq;
using UnityEditor.SceneManagement;
using UnityEngine;
using Workshop.Interaction;
using Workshop.Puzzles;
using Workshop.View;

namespace Workshop.EditorTools
{
    /// <summary>Renders every view of the room scene to PNG, for reviewing the generated art without opening the editor,
    /// then the <see cref="OpenShots"/>, then the code shot: <see cref="CodeShot"/>.png, the safe close-up with its
    /// dials turned to the code (Symbols.SafeCode) by CodeDial itself, so the symbols the drums show can be checked;
    /// then the tune shot: <see cref="TuneShot"/>.png, the desk close-up as the music box plays, with the crank inserted
    /// and the tune's first symbol lit by MusicBoxDisplay itself. Every run writes them; nothing is saved to the
    /// scene.</summary>
    public static class ViewCapture
    {
        public const string TuneShot = "zoom_desk_tune";
        const string TuneView = "zoom_desk";
        public const string CodeShot = "zoom_safe_code";
        const string CodeView = "zoom_safe";

        /// <summary>Each container's close-up again with its puzzle's flag set, the painting with the lens showing '10:15'
        /// as the magnifier reveals it, and the north wall with the door swung open as the ending shows it: the part at
        /// its FlagMotion open pose and the items its FlagVisibility reveals shown, as the game shows them. Only that one
        /// flag is set per shot, and nothing is picked up.</summary>
        public static readonly (string Shot, string View, string Flag)[] OpenShots =
        {
            ("zoom_shelf_open", "zoom_shelf", "p1_books"),
            ("zoom_desk_open", "zoom_desk", "p2_drawer"),
            ("zoom_clock_open", "zoom_clock", "p4_clock"),
            ("zoom_safe_open", "zoom_safe", "p6_safe"),
            ("zoom_painting_open", "zoom_painting", "p3_painting"),
            ("wall_n_door_open", "wall_n", "door_open"),
        };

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

            // Edit mode runs no Start, so this does what FlagMotion.Pose(1) and FlagVisibility.Apply would, then undoes it.
            var motions = UnityEngine.Object.FindObjectsByType<FlagMotion>(FindObjectsSortMode.None);
            var reveals = UnityEngine.Object.FindObjectsByType<FlagVisibility>(FindObjectsSortMode.None);
            foreach (var (shot, viewId, flag) in OpenShots)
            {
                var view = viewPoints.FirstOrDefault(v => v.id == viewId);
                if (view == null)
                    continue;
                var moved = motions.Where(m => m.flag == flag)
                    .Select(m => (m, m.target.localPosition, m.target.localRotation)).ToList();
                var shown = reveals.Where(r => r.showWhen == flag).SelectMany(r => r.targets)
                    .Select(t => (t, t.activeSelf)).ToList();
                foreach (var (m, _, _) in moved)
                    m.target.SetLocalPositionAndRotation(m.target.localPosition + m.openOffset,
                        m.target.localRotation * Quaternion.Euler(m.openEuler));
                foreach (var (item, _) in shown)
                    item.SetActive(true);
                Shot(view, shot);
                foreach (var (m, position, rotation) in moved)
                    m.target.SetLocalPositionAndRotation(position, rotation);
                foreach (var (item, wasActive) in shown)
                    item.SetActive(wasActive);
            }

            var safe = viewPoints.FirstOrDefault(v => v.id == CodeView);
            var codeLock = UnityEngine.Object.FindFirstObjectByType<CodeLockPuzzle>();
            if (safe != null && codeLock != null)
            {
                var rest = codeLock.dials.Select(d => d.transform.localRotation).ToArray();
                for (int i = 0; i < codeLock.dials.Length; i++)
                    codeLock.dials[i].Show(Symbols.SafeCode[i]);
                Shot(safe, CodeShot);
                for (int i = 0; i < codeLock.dials.Length; i++)
                    codeLock.dials[i].transform.localRotation = rest[i];
            }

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
