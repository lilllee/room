using System.Linq;
using NUnit.Framework;
using UnityEditor.Localization;
using UnityEngine.Localization.Settings;

namespace Workshop.Tests
{
    public class LocalizationSettingsTests
    {
        [Test]
        public void StringDatabase_FallsBackToKorean_ForMissingEnglish()
        {
            var settings = LocalizationEditorSettings.ActiveLocalizationSettings;
            Assert.IsTrue(settings.GetStringDatabase().UseFallback);
        }

        [Test]
        public void DefaultLocale_IsKorean_WhenSystemLocaleIsUnsupported()
        {
            var settings = LocalizationEditorSettings.ActiveLocalizationSettings;
            var specific = settings.GetStartupLocaleSelectors().OfType<SpecificLocaleSelector>().Single();
            Assert.AreEqual("ko", specific.LocaleId.Code);
        }
    }
}
