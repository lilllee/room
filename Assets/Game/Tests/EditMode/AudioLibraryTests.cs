using System;
using NUnit.Framework;
using UnityEditor;
using Workshop.Audio;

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
            Assert.AreEqual(60f, library.ambience.length, 0.05f);
        }
    }
}
