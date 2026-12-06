using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.AddressableAssets;
using UnityEditor.AddressableAssets.Settings;
using UnityEditor.Localization;
using UnityEngine;
using UnityEngine.Localization;
using UnityEngine.Localization.Metadata;
using UnityEngine.Localization.Settings;
using UnityEngine.Localization.Tables;

namespace Workshop.EditorTools
{
    /// <summary>
    /// Builds the "Game" string table from Assets/Game/Localization/Source/strings.tsv,
    /// which is the single source of truth for all player-facing text.
    /// </summary>
    public static class LocalizationImporter
    {
        public const string TableName = "Game";
        const string Root = "Assets/Game/Localization";
        const string TsvAssetPath = Root + "/Source/strings.tsv";

        public readonly struct TsvRow
        {
            public TsvRow(string key, string ko, string en)
            {
                Key = key;
                Ko = ko;
                En = en;
            }

            public string Key { get; }
            public string Ko { get; }
            public string En { get; }
        }

        public static IReadOnlyList<TsvRow> ReadTsv(string path) =>
            File.ReadAllLines(path)
                .Skip(1)
                .Where(line => line.Trim().Length > 0)
                .Select(line => line.Split('\t'))
                .Select(cells => new TsvRow(
                    cells[0].Trim(),
                    Unescape(Cell(cells, 1)),
                    Unescape(Cell(cells, 2))))
                .ToList();

        public static void Import()
        {
            var settings = EnsureSettings();
            var ko = EnsureLocale("ko");
            var en = EnsureLocale("en");
            if (en.Metadata.GetMetadata<FallbackLocale>() == null)
            {
                en.Metadata.AddMetadata(new FallbackLocale(ko));
                EditorUtility.SetDirty(en);
            }

            // Korean is the source language: untranslated English lines show Korean, and a system
            // language we do not ship (no selector matches) starts the game in Korean.
            settings.GetStringDatabase().UseFallback = true;
            foreach (var selector in settings.GetStartupLocaleSelectors().OfType<SpecificLocaleSelector>())
                selector.LocaleId = ko.Identifier;
            EditorUtility.SetDirty(settings);

            // The tables are Addressables: build them with every player build, whatever this machine's preference says.
            var addressables = AddressableAssetSettingsDefaultObject.Settings;
            if (addressables != null && addressables.BuildAddressablesWithPlayerBuild != AddressableAssetSettings.PlayerBuildOption.BuildWithPlayer)
            {
                addressables.BuildAddressablesWithPlayerBuild = AddressableAssetSettings.PlayerBuildOption.BuildWithPlayer;
                EditorUtility.SetDirty(addressables);
            }

            var collection = LocalizationEditorSettings.GetStringTableCollection(TableName)
                ?? LocalizationEditorSettings.CreateStringTableCollection(
                    TableName, Root + "/Tables", new List<Locale> { ko, en });

            var rows = ReadTsv(TsvAssetPath);
            var keys = new HashSet<string>(rows.Select(r => r.Key));
            foreach (var stale in collection.SharedData.Entries.Select(e => e.Key).Where(k => !keys.Contains(k)).ToList())
                collection.SharedData.RemoveKey(stale);

            var koTable = (StringTable)collection.GetTable("ko");
            var enTable = (StringTable)collection.GetTable("en");
            foreach (var row in rows)
            {
                if (!collection.SharedData.Contains(row.Key))
                    collection.SharedData.AddKey(row.Key);
                SetEntry(koTable, row.Key, row.Ko);
                SetEntry(enTable, row.Key, row.En);
            }

            EditorUtility.SetDirty(collection.SharedData);
            EditorUtility.SetDirty(koTable);
            EditorUtility.SetDirty(enTable);
            EditorUtility.SetDirty(settings);
            AssetDatabase.SaveAssets();
            Debug.Log($"[Localization] Imported {rows.Count} rows into '{TableName}'.");
        }

        static void SetEntry(StringTable table, string key, string value)
        {
            if (string.IsNullOrEmpty(value))
            {
                table.RemoveEntry(key);
                return;
            }
            var entry = table.GetEntry(key);
            if (entry == null)
                table.AddEntry(key, value);
            else
                entry.Value = value;
        }

        static LocalizationSettings EnsureSettings()
        {
            var settings = LocalizationEditorSettings.ActiveLocalizationSettings;
            if (settings != null)
                return settings;

            Directory.CreateDirectory(Root);
            settings = ScriptableObject.CreateInstance<LocalizationSettings>();
            AssetDatabase.CreateAsset(settings, Root + "/LocalizationSettings.asset");
            LocalizationEditorSettings.ActiveLocalizationSettings = settings;
            return settings;
        }

        static Locale EnsureLocale(string code)
        {
            var existing = LocalizationEditorSettings.GetLocales().FirstOrDefault(l => l.Identifier.Code == code);
            if (existing != null)
                return existing;

            Directory.CreateDirectory(Root + "/Locales");
            var locale = Locale.CreateLocale(code);
            AssetDatabase.CreateAsset(locale, $"{Root}/Locales/{code}.asset");
            LocalizationEditorSettings.AddLocale(locale);
            return locale;
        }

        static string Cell(string[] cells, int index) => index < cells.Length ? cells[index] : "";

        static string Unescape(string value) => value.Trim().Replace("\\n", "\n");
    }
}
