using System.Collections;
using System.IO;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;
using UnityEngine.UIElements;
using Workshop.UI;

namespace Workshop.Tests
{
    /// <summary>
    /// Not a test: renders the HUD over the room for visual review. Run by name:
    /// tools/unity.sh test PlayMode Workshop.Tests.HudCapture
    /// </summary>
    [Explicit, Category("Capture")]
    public class HudCapture : RoomSceneFixture
    {
        static readonly string[] Size = (System.Environment.GetEnvironmentVariable("WORKSHOP_CAPTURE_SIZE") ?? "1920x1080").Split('x');
        static readonly int W = int.Parse(Size[0]), H = int.Parse(Size[1]);

        [UnityTest]
        public IEnumerator CaptureStates()
        {
            string dir = System.Environment.GetEnvironmentVariable("WORKSHOP_CAPTURE_DIR") ?? "Logs/captures";
            Directory.CreateDirectory(dir);
            var panel = Hud.GetComponent<UIDocument>().panelSettings;
            var uiTarget = new RenderTexture(W, H, 24, RenderTextureFormat.ARGB32);
            panel.targetTexture = uiTarget;
            panel.clearColor = true;
            panel.colorClearValue = Color.clear;

            Session.State.Inventory.Add("note1");
            Session.State.Inventory.Add("small_key");
            Session.State.Inventory.Add("magnifier");
            Session.State.Inventory.Select("small_key");
            Session.Say(Texts.Get("obj.coat"));
            yield return Shot(dir, "hud_wall", uiTarget);

            Views.GoTo("zoom_desk");
            yield return new WaitForSeconds(0.6f);
            Session.Say(Texts.Get("obj.coat"));
            yield return Shot(dir, "hud_zoom", uiTarget);

            Click(Root.Query<VisualElement>(className: "slot").AtIndex(0), 2);
            yield return Shot(dir, "hud_note", uiTarget);
            Click(Root.Q<Button>("viewer-close"));

            Click(Root.Q<Button>("hint"));
            Click(Root.Q<Button>("hint-more"));
            Click(Root.Q<Button>("hint-more"));
            yield return Shot(dir, "hud_hint", uiTarget);
            Click(Root.Q<Button>("hint-close"));

            Hud.OpenPause();
            yield return Shot(dir, "menu_pause", uiTarget);
            Click(Root.Q<Button>("pause-settings"));
            yield return Shot(dir, "menu_settings", uiTarget);
            Hud.CloseAll();

            var ending = Object.FindFirstObjectByType<EndingView>();
            ending.doorSeconds = 0.1f;
            ending.whiteSeconds = 0.3f;
            ending.lineSeconds = 0.2f;
            Session.State.RevealHint("p1");
            Session.State.SetFlag(Session.Room.escapeFlag);
            yield return new WaitForSeconds(2.5f);
            yield return Shot(dir, "menu_ending", uiTarget);

            panel.targetTexture = null;

            yield return LoadScene(TitleScene);
            yield return Frames(3);
            var titlePanel = Object.FindFirstObjectByType<TitleView>().GetComponent<UIDocument>().panelSettings;
            titlePanel.targetTexture = uiTarget;
            yield return Shot(dir, "menu_title", uiTarget);
            titlePanel.targetTexture = null;
        }

        IEnumerator Shot(string dir, string name, RenderTexture ui)
        {
            yield return new WaitForSeconds(0.4f);

            var cam = Camera.main;
            var world = RenderTexture.GetTemporary(W, H, 24, RenderTextureFormat.ARGB32);
            cam.targetTexture = world;
            cam.Render();
            cam.targetTexture = null;

            var a = Read(world);
            var b = Read(ui);
            var pa = a.GetPixels();
            var pb = b.GetPixels();
            for (int i = 0; i < pa.Length; i++)
                pa[i] = Color.Lerp(pa[i], new Color(pb[i].r, pb[i].g, pb[i].b, 1), pb[i].a);
            a.SetPixels(pa);
            File.WriteAllBytes(Path.Combine(dir, name + ".png"), a.EncodeToPNG());
            RenderTexture.ReleaseTemporary(world);
        }

        static Texture2D Read(RenderTexture rt)
        {
            RenderTexture.active = rt;
            var t = new Texture2D(rt.width, rt.height, TextureFormat.RGBA32, false);
            t.ReadPixels(new Rect(0, 0, rt.width, rt.height), 0, 0);
            t.Apply();
            RenderTexture.active = null;
            return t;
        }
    }
}
