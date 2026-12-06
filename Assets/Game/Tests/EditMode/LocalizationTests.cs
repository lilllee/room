using System.IO;
using System.Linq;
using NUnit.Framework;
using UnityEditor.Localization;
using UnityEngine;
using UnityEngine.Localization.Tables;
using Workshop.EditorTools;

namespace Workshop.Tests
{
    public class LocalizationTests
    {
        static string TsvPath => Path.Combine(Application.dataPath, "Game/Localization/Source/strings.tsv");

        [Test]
        public void Tsv_EveryRowHasKeyAndKo()
        {
            var rows = LocalizationImporter.ReadTsv(TsvPath);

            Assert.Greater(rows.Count, 80);
            Assert.IsTrue(rows.All(r => r.Key.Length > 0 && r.Ko.Length > 0));
        }

        [Test]
        public void Tsv_NoDuplicateKeys()
        {
            var duplicates = LocalizationImporter.ReadTsv(TsvPath)
                .GroupBy(r => r.Key).Where(g => g.Count() > 1).Select(g => g.Key);

            CollectionAssert.IsEmpty(duplicates);
        }

        [Test]
        public void Tsv_NoDuplicateKoValues_ForObjKeys()
        {
            var duplicates = LocalizationImporter.ReadTsv(TsvPath)
                .Where(r => r.Key.StartsWith("obj."))
                .GroupBy(r => r.Ko).Where(g => g.Count() > 1).Select(g => g.Key);

            CollectionAssert.IsEmpty(duplicates);
        }

        [Test]
        public void Tsv_UnescapesNewlines()
        {
            var note = LocalizationImporter.ReadTsv(TsvPath).Single(r => r.Key == "item.note1.text");

            StringAssert.Contains("\n", note.Ko);
            StringAssert.DoesNotContain("\\n", note.Ko);
        }

        [Test]
        public void Table_ContainsAllTsvKeys()
        {
            var collection = LocalizationEditorSettings.GetStringTableCollection(LocalizationImporter.TableName);
            Assert.IsNotNull(collection, "Run LocalizationImporter.Import first.");
            var ko = (StringTable)collection.GetTable("ko");

            foreach (var row in LocalizationImporter.ReadTsv(TsvPath))
                Assert.AreEqual(row.Ko, ko.GetEntry(row.Key)?.Value, row.Key);
        }

        [Test]
        public void Locales_KoAndEnExist_EnFallsBackToKo()
        {
            var locales = LocalizationEditorSettings.GetLocales();

            Assert.IsTrue(locales.Any(l => l.Identifier.Code == "ko"));
            var en = locales.Single(l => l.Identifier.Code == "en");
            var fallback = en.Metadata.GetMetadata<UnityEngine.Localization.Metadata.FallbackLocale>();
            Assert.AreEqual("ko", fallback?.Locale?.Identifier.Code);
        }
    }
}
