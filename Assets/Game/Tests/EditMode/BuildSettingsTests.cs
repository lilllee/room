using System;
using System.IO;
using System.Linq;
using NUnit.Framework;
using UnityEditor.AddressableAssets;
using UnityEditor.AddressableAssets.Settings;
using Workshop.UI;

namespace Workshop.Tests
{
    public class BuildSettingsTests
    {
        const string StringsPath = "Assets/Game/Localization/Source/strings.tsv";

        [Test]
        public void Addressables_AreBuiltWithEveryPlayerBuild()
        {
            // Localization tables are Addressables: a player built without them shows no text at all.
            Assert.AreEqual(AddressableAssetSettings.PlayerBuildOption.BuildWithPlayer,
                AddressableAssetSettingsDefaultObject.Settings.BuildAddressablesWithPlayerBuild);
        }

        [Test]
        public void Settings_OffersOnlyLanguagesWithEveryLineTranslated()
        {
            var rows = File.ReadAllLines(StringsPath).Where(r => r.Length > 0).ToArray();
            var header = rows[0].Split('\t');
            foreach (string code in SettingsView.LanguageCodes)
            {
                int column = Array.IndexOf(header, code);
                Assert.GreaterOrEqual(column, 1, $"strings.tsv has a column for {code}");
                foreach (var row in rows.Skip(1))
                {
                    var cells = row.Split('\t');
                    Assert.IsTrue(column < cells.Length && cells[column].Length > 0, $"{code} has no text for {cells[0]}");
                }
            }
        }
    }
}
