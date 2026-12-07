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

        /// <summary>The licence every Stable Audio sound carries, word for word (the plan's Global Constraints).</summary>
        const string StabilityLicence =
            "Stability AI Community License — free under USD 1M annual revenue; commercial use requires registration";

        static AudioLibrary Library() => AssetDatabase.LoadAssetAtPath<AudioLibrary>(LibraryPath);

        static string CreditsPath => Path.Combine(AudioBuilder.Folder, "CREDITS.md");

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
            var path = CreditsPath;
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

        /// <summary>A Stable Audio line's licence field is the plan's Stability wording exactly, not merely present.</summary>
        [Test]
        public void Credits_StableAudioSoundsCarryTheExactStabilityLicence()
        {
            var lines = File.ReadAllLines(CreditsPath).Where(l => l.StartsWith("- `") && l.Contains("model: Stable Audio")).ToArray();
            Assert.IsNotEmpty(lines, "the shipped Stable Audio sounds");
            foreach (var line in lines)
                Assert.AreEqual(StabilityLicence, Licence(line), line.Substring(0, line.IndexOf('—')));
        }

        /// <summary>The text after "licence: " up to the next field ("; prompt: ") or the end of the line.</summary>
        static string Licence(string line)
        {
            const string key = "; licence: ", next = "; prompt: ";
            int start = line.IndexOf(key, StringComparison.Ordinal);
            Assert.GreaterOrEqual(start, 0, "no licence field: " + line);
            start += key.Length;
            int end = line.IndexOf(next, start, StringComparison.Ordinal);
            return end < 0 ? line.Substring(start) : line.Substring(start, end - start);
        }
    }
}
