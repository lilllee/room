using System.IO;
using NUnit.Framework;
using UnityEngine;

namespace Workshop.Tests
{
    public class IconFramingTests
    {
        static readonly string[] Ids = { "crank", "door_key", "magnifier", "note1", "note2", "note3", "note4", "small_key" };
        const float MinMargin = 0.04f;
        const int CentreTolerancePx = 6;

        static void Bbox(string id, out int x0, out int y0, out int x1, out int y1, out int size)
        {
            var tex = new Texture2D(2, 2);
            Assert.IsTrue(tex.LoadImage(File.ReadAllBytes($"Assets/Game/Art/Icons/{id}.png")), id);
            size = tex.width;
            var px = tex.GetPixels32();
            x0 = y0 = int.MaxValue; x1 = y1 = -1;
            for (int y = 0; y < tex.height; y++)
                for (int x = 0; x < tex.width; x++)
                    if (px[y * tex.width + x].a > 8)
                    {
                        if (x < x0) x0 = x; if (x > x1) x1 = x;
                        if (y < y0) y0 = y; if (y > y1) y1 = y;
                    }
            Assert.GreaterOrEqual(x1, 0, id + " is empty");
        }

        [Test]
        public void EveryIcon_KeepsAMarginFromAllEdges()
        {
            foreach (var id in Ids)
            {
                Bbox(id, out var x0, out var y0, out var x1, out var y1, out var size);
                int margin = Mathf.CeilToInt(size * MinMargin);
                Assert.GreaterOrEqual(x0, margin, $"{id} left bbox {x0}..{x1}");
                Assert.GreaterOrEqual(y0, margin, $"{id} bottom bbox {y0}..{y1}");
                Assert.LessOrEqual(x1, size - 1 - margin, $"{id} right bbox {x0}..{x1}");
                Assert.LessOrEqual(y1, size - 1 - margin, $"{id} top bbox {y0}..{y1}");
            }
        }

        [Test]
        public void EveryIcon_IsCentred()
        {
            foreach (var id in Ids)
            {
                Bbox(id, out var x0, out var y0, out var x1, out var y1, out var size);
                Assert.LessOrEqual(Mathf.Abs((x0 + x1) / 2f - (size - 1) / 2f), CentreTolerancePx, $"{id} x {x0}..{x1}");
                Assert.LessOrEqual(Mathf.Abs((y0 + y1) / 2f - (size - 1) / 2f), CentreTolerancePx, $"{id} y {y0}..{y1}");
            }
        }
    }
}
