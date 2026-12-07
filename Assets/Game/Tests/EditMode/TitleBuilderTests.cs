using System.IO;
using NUnit.Framework;
using UnityEngine;
using Workshop.EditorTools;

namespace Workshop.Tests
{
    /// <summary>
    /// The title backdrop (Art/Title/title_bg.png) is rewritten only when the room's look changed: a render that differs
    /// from the committed picture by no more than run-to-run noise keeps the file as it is, so Pipeline.BuildAll leaves no
    /// binary churn behind.
    /// </summary>
    public class TitleBuilderTests
    {
        static readonly string Dir = Path.Combine(Path.GetTempPath(), "workshop_title_builder_tests");
        static string Png => Path.Combine(Dir, "title_bg.png");

        [SetUp]
        public void SetUp()
        {
            if (Directory.Exists(Dir)) Directory.Delete(Dir, true);
            Directory.CreateDirectory(Dir);
        }

        [TearDown]
        public void TearDown()
        {
            if (Directory.Exists(Dir)) Directory.Delete(Dir, true);
        }

        /// <summary>A w x h RGB24 picture: a smooth ramp, plus <paramref name="offset"/> levels on the pixels <paramref name="where"/> picks.</summary>
        static Texture2D Picture(int w = 48, int h = 27, int offset = 0, System.Func<int, int, bool> where = null)
        {
            var image = new Texture2D(w, h, TextureFormat.RGB24, false);
            var px = new Color32[w * h];
            for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
            {
                int d = where != null && where(x, y) ? offset : 0;
                px[y * w + x] = new Color32((byte)(40 + x + d), (byte)(30 + y + d), (byte)(60 + d), 255);
            }
            image.SetPixels32(px);
            return image;
        }

        static bool Write(Texture2D image)
        {
            try { return TitleBuilder.WriteUnlessSame(Png, image); }
            finally { Object.DestroyImmediate(image); }
        }

        [Test]
        public void WriteUnlessSame_WritesTheFirstPicture()
        {
            Assert.IsTrue(Write(Picture()));
            FileAssert.Exists(Png);
        }

        [Test]
        public void WriteUnlessSame_KeepsTheFile_WhenTheRenderDiffersOnlyByNoise()
        {
            Write(Picture());
            var before = File.ReadAllBytes(Png);
            var noisy = Picture(offset: TitleBuilder.SameWithin, where: (x, y) => (x * 7 + y * 3) % 11 == 0);
            CollectionAssert.AreNotEqual(before, noisy.EncodeToPNG(), "the noisy picture encodes to other bytes");

            Assert.IsFalse(Write(noisy), $"within {TitleBuilder.SameWithin} levels on every channel: the same backdrop");
            CollectionAssert.AreEqual(before, File.ReadAllBytes(Png), "the file is left as it was");
        }

        [Test]
        public void WriteUnlessSame_Rewrites_WhenThePictureChanged()
        {
            Write(Picture());
            var before = File.ReadAllBytes(Png);

            Assert.IsTrue(Write(Picture(offset: TitleBuilder.SameWithin + 1, where: (x, y) => x == 20 && y == 10)),
                "one pixel past the noise is a change");
            CollectionAssert.AreNotEqual(before, File.ReadAllBytes(Png));
        }

        [Test]
        public void WriteUnlessSame_Rewrites_WhenTheSizeChanged()
        {
            Write(Picture());
            Assert.IsTrue(Write(Picture(w: 50)));
        }
    }
}
