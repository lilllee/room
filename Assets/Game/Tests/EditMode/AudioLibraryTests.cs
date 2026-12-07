using System;
using System.IO;
using System.Linq;
using NUnit.Framework;
using UnityEditor;
using Workshop.Audio;
using Workshop.EditorTools;

namespace Workshop.Tests
{
    public class AudioLibraryTests
    {
        const string LibraryPath = "Assets/Game/Audio/AudioLibrary.asset";

        static AudioLibrary Library() => AssetDatabase.LoadAssetAtPath<AudioLibrary>(LibraryPath);

        [Test]
        public void AllSfxEnumValues_HaveClip()
        {
            var library = Library();
            Assert.IsNotNull(library, "run Workshop.EditorTools.AudioBuilder.Build");
            foreach (Sfx sfx in Enum.GetValues(typeof(Sfx)))
            {
                var clip = library.Clip(sfx);
                Assert.IsNotNull(clip, sfx.ToString());
                Assert.Greater(clip.length, 0f, sfx.ToString());
            }
        }

        [Test]
        public void MusicBoxAndAmbience_HaveClips()
        {
            var library = Library();
            Assert.IsNotNull(library.musicBox);
            Assert.IsNotNull(library.ambience);
            Assert.Greater(library.ambience.length, 30f, "a loop long enough not to be noticed");
        }

        [Test]
        public void Credits_ListEveryShippedSound()
        {
            var path = Path.Combine(AudioBuilder.Folder, "CREDITS.md");
            Assert.IsTrue(File.Exists(path), "missing " + path);
            var lines = File.ReadAllLines(path);
            var names = Enum.GetValues(typeof(Sfx)).Cast<Sfx>().Select(AudioBuilder.FileName)
                .Concat(new[] { "music_box", "ambience" });
            foreach (var name in names)
            {
                var line = lines.FirstOrDefault(l => l.StartsWith("- `" + name + "`"));
                Assert.IsNotNull(line, name + " has no CREDITS line");
                StringAssert.Contains("source:", line, name);
                StringAssert.Contains("model:", line, name);
                StringAssert.Contains("licence:", line, name);
            }
        }
    }
}
