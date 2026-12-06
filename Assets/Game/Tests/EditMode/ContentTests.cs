using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using UnityEditor;
using UnityEditor.Localization;
using UnityEngine.Localization;
using UnityEngine.Localization.Tables;
using Workshop.Content;
using Workshop.EditorTools;

namespace Workshop.Tests
{
    public class ContentTests
    {
        static RoomDef Room => AssetDatabase.LoadAssetAtPath<RoomDef>(ContentBuilder.Room01Path);

        static StringTable Ko =>
            (StringTable)LocalizationEditorSettings.GetStringTableCollection(LocalizationImporter.TableName).GetTable("ko");

        static void AssertResolves(LocalizedString text, string expectedKey)
        {
            Assert.IsFalse(text.IsEmpty, expectedKey);
            Assert.AreEqual(expectedKey, text.TableEntryReference.Key);
            Assert.IsNotNull(Ko.GetEntry(expectedKey), expectedKey);
        }

        [Test]
        public void Room01_HasSevenPuzzlesInOrder()
        {
            CollectionAssert.AreEqual(
                new[] { "p1", "p2", "p3", "p4", "p5", "p6", "door" },
                Room.puzzles.Select(p => p.id));
            Assert.AreEqual("door_open", Room.escapeFlag);
            Assert.AreEqual("p4_clock", Room.Steps[3].SolvedFlag);
        }

        [Test]
        public void Room01_EveryPuzzleHasThreeHints()
        {
            foreach (var puzzle in Room.puzzles)
            {
                Assert.AreEqual(3, puzzle.hints.Length, puzzle.id);
                for (int i = 0; i < 3; i++)
                    AssertResolves(puzzle.hints[i], $"hint.{puzzle.id}.{i + 1}");
            }
        }

        [Test]
        public void Room01_EveryItemHasNameAndDesc()
        {
            CollectionAssert.AreEquivalent(
                new[] { "note1", "note2", "note3", "note4", "small_key", "magnifier", "crank", "door_key" },
                Room.items.Select(i => i.id));

            foreach (var item in Room.items)
            {
                AssertResolves(item.displayName, $"item.{item.id}");
                if (item.IsNote)
                    AssertResolves(item.readText, $"item.{item.id}.text");
                else
                    AssertResolves(item.description, $"item.{item.id}.desc");
            }
        }

        // Which items each puzzle consumes, and which items solving it makes available.
        static readonly Dictionary<string, string[]> Requires = new()
        {
            ["p2"] = new[] { "small_key" },
            ["p3"] = new[] { "magnifier" },
            ["p5"] = new[] { "crank" },
            ["door"] = new[] { "door_key" },
        };

        static readonly Dictionary<string, string[]> Grants = new()
        {
            ["p1"] = new[] { "small_key" },
            ["p2"] = new[] { "magnifier", "note2" },
            ["p4"] = new[] { "crank" },
            ["p5"] = new[] { "note3" },
            ["p6"] = new[] { "door_key", "note4" },
        };

        [Test]
        public void Room01_ChainIsCompletable()
        {
            var available = new HashSet<string> { "note1" };
            foreach (var puzzle in Room.puzzles)
            {
                if (Requires.TryGetValue(puzzle.id, out var needed))
                    foreach (string item in needed)
                        Assert.IsTrue(available.Contains(item), $"{puzzle.id} needs {item} before it is obtainable");
                if (Grants.TryGetValue(puzzle.id, out var granted))
                    available.UnionWith(granted);
            }
            CollectionAssert.IsSubsetOf(available, Room.items.Select(i => i.id));
        }
    }
}
