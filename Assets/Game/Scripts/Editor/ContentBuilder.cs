using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Localization;
using Workshop.Content;

namespace Workshop.EditorTools
{
    /// <summary>Creates or updates the item, puzzle and room assets for room 01.</summary>
    public static class ContentBuilder
    {
        public const string Folder = "Assets/Game/Content";
        public const string Room01Path = Folder + "/Room01.asset";

        static readonly (string id, string flag)[] Puzzles =
        {
            ("p1", "p1_books"),
            ("p2", "p2_drawer"),
            ("p3", "p3_painting"),
            ("p4", "p4_clock"),
            ("p5", "p5_musicbox"),
            ("p6", "p6_safe"),
            ("door", "door_open"),
        };

        static readonly string[] Notes = { "note1", "note2", "note3", "note4" };
        static readonly string[] Tools = { "small_key", "magnifier", "crank", "door_key" };

        public static void Build()
        {
            Directory.CreateDirectory(Folder);

            var items = Notes.Select(id => Item(id, isNote: true))
                .Concat(Tools.Select(id => Item(id, isNote: false)))
                .ToArray();

            var puzzles = Puzzles.Select(p => Puzzle(p.id, p.flag)).ToArray();

            var room = LoadOrCreate<RoomDef>(Room01Path);
            room.id = "room01";
            room.puzzles = puzzles;
            room.items = items;
            room.escapeFlag = "door_open";
            EditorUtility.SetDirty(room);

            AssetDatabase.SaveAssets();
            Debug.Log($"[Content] Room01: {puzzles.Length} puzzles, {items.Length} items.");
        }

        static ItemDef Item(string id, bool isNote)
        {
            var item = LoadOrCreate<ItemDef>($"{Folder}/Items/{id}.asset");
            item.id = id;
            item.displayName = Text($"item.{id}");
            item.description = isNote ? new LocalizedString() : Text($"item.{id}.desc");
            item.readText = isNote ? Text($"item.{id}.text") : new LocalizedString();
            EditorUtility.SetDirty(item);
            return item;
        }

        static PuzzleDef Puzzle(string id, string flag)
        {
            var puzzle = LoadOrCreate<PuzzleDef>($"{Folder}/Puzzles/{id}.asset");
            puzzle.id = id;
            puzzle.solvedFlag = flag;
            puzzle.hints = Enumerable.Range(1, 3).Select(i => Text($"hint.{id}.{i}")).ToArray();
            EditorUtility.SetDirty(puzzle);
            return puzzle;
        }

        public static LocalizedString Text(string key) => new(LocalizationImporter.TableName, key);

        static T LoadOrCreate<T>(string path) where T : ScriptableObject
        {
            var asset = AssetDatabase.LoadAssetAtPath<T>(path);
            if (asset != null)
                return asset;
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            asset = ScriptableObject.CreateInstance<T>();
            AssetDatabase.CreateAsset(asset, path);
            return asset;
        }
    }
}
