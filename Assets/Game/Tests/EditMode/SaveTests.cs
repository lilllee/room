using System.IO;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;
using Workshop.Core;

namespace Workshop.Tests
{
    public class SaveTests
    {
        string dir;
        string path;

        [SetUp]
        public void SetUp()
        {
            dir = Path.Combine(Application.temporaryCachePath, "SaveTests");
            if (Directory.Exists(dir)) Directory.Delete(dir, true);
            Directory.CreateDirectory(dir);
            path = Path.Combine(dir, "save.json");
        }

        [TearDown]
        public void TearDown() => Directory.Delete(dir, true);

        [Test]
        [UnityPlatform(RuntimePlatform.OSXEditor, RuntimePlatform.LinuxEditor)]
        public void LoadOrDefault_UnreadableFile_ReturnsFallback()
        {
            File.WriteAllText(path, "{}");
            Chmod("000", path);
            try
            {
                var value = new JsonFile<SaveData>(path).LoadOrDefault(() => new SaveData { version = -1 });
                Assert.AreEqual(-1, value.version, "a save the game may not read falls back to a new game");
            }
            finally
            {
                Chmod("644", path);
            }
        }

        [Test]
        public void TrySave_WhenTheFileCannotBeWritten_ReturnsFalse()
        {
            Directory.CreateDirectory(path); // a folder where the file should go: every write fails

            Assert.IsFalse(new JsonFile<SaveData>(path).TrySave(new SaveData()));
        }

        static void Chmod(string mode, string file)
        {
            using var chmod = System.Diagnostics.Process.Start("/bin/chmod", $"{mode} \"{file}\"");
            chmod.WaitForExit();
        }

        [Test]
        public void RoundTrip_PreservesFlagsItemsOrderAndHints()
        {
            var state = new GameState();
            state.SetFlag("p1_books");
            state.SetFlag("got_small_key");
            state.Inventory.Add("note1");
            state.Inventory.Add("small_key");
            state.RevealHint("p1");
            state.RevealHint("p1");

            var file = new JsonFile<SaveData>(path);
            file.Save(SaveSerializer.Capture(state));
            var restored = SaveSerializer.Restore(file.LoadOrDefault(() => null));

            CollectionAssert.AreEquivalent(state.Flags, restored.Flags);
            CollectionAssert.AreEqual(new[] { "note1", "small_key" }, restored.Inventory.Items);
            Assert.AreEqual(2, restored.HintLevel("p1"));
        }

        [Test]
        public void Load_CorruptJson_ReturnsFallbackAndKeepsBak()
        {
            File.WriteAllText(path, "{not json");
            var fallback = new SettingsData();

            var loaded = new JsonFile<SettingsData>(path).LoadOrDefault(() => fallback);

            Assert.AreSame(fallback, loaded);
            Assert.IsTrue(File.Exists(path + ".bak"));
            Assert.IsFalse(File.Exists(path));
        }

        [Test]
        public void Load_EmptyFile_ReturnsFallback()
        {
            File.WriteAllText(path, "");
            var fallback = new SaveData();

            Assert.AreSame(fallback, new JsonFile<SaveData>(path).LoadOrDefault(() => fallback));
        }

        [Test]
        public void Load_Missing_ReturnsFallback()
        {
            var fallback = new SaveData();

            var file = new JsonFile<SaveData>(path);

            Assert.IsFalse(file.Exists);
            Assert.AreSame(fallback, file.LoadOrDefault(() => fallback));
        }

        [Test]
        public void Save_OverwritesExisting_LeavesNoTmpFile()
        {
            var file = new JsonFile<SettingsData>(path);
            file.Save(new SettingsData { master = 0.1f });
            file.Save(new SettingsData { master = 0.5f });

            Assert.IsFalse(File.Exists(path + ".tmp"));
            Assert.AreEqual(0.5f, file.LoadOrDefault(() => null).master);
        }

        [Test]
        public void Delete_RemovesFile()
        {
            var file = new JsonFile<SaveData>(path);
            file.Save(new SaveData());
            file.Delete();

            Assert.IsFalse(file.Exists);
        }

        [Test]
        public void SettingsData_Defaults()
        {
            var settings = new SettingsData();

            Assert.IsTrue(settings.fullscreen);
            Assert.AreEqual(0.8f, settings.master);
            Assert.AreEqual("ko", settings.locale);
        }
    }
}
