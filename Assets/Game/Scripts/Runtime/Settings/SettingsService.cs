using System;
using System.IO;
using UnityEngine;
using UnityEngine.Audio;
using UnityEngine.Localization.Settings;
using Workshop.Core;

namespace Workshop.Settings
{
    /// <summary>The player's settings: loaded once at startup, applied immediately on change, saved on every change.</summary>
    public static class SettingsService
    {
        public const string MasterParam = "MasterVolume";
        public const string SfxParam = "SfxVolume";
        public const string MusicParam = "MusicVolume";

        public static string PathOverride;

        static SettingsData current;

        /// <summary>Set by the audio service once its mixer exists; volumes apply to it.</summary>
        public static AudioMixer Mixer { get; set; }

        public static SettingsData Current => current ??= Load();

        public static event Action<SettingsData> Applied;

        static JsonFile<SettingsData> File() =>
            new(PathOverride ?? Path.Combine(Application.persistentDataPath, "settings.json"));

        public static SettingsData Load() => File().LoadOrDefault(() => new SettingsData());

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        static void LoadAtStartup()
        {
            current = null;
            if (!Application.isEditor)
                Apply(Current, save: false);
        }

        /// <summary>Makes <paramref name="settings"/> current, applies it to screen, audio and language, and saves it.</summary>
        public static void Apply(SettingsData settings, bool save = true)
        {
            current = settings;
            ApplyScreen(settings);
            ApplyVolumes(settings);
            ApplyLocale(settings.locale);
            if (save)
                File().Save(settings);
            Applied?.Invoke(settings);
        }

        public static void ApplyVolumes(SettingsData settings)
        {
            if (Mixer == null)
                return;
            Mixer.SetFloat(MasterParam, AudioMath.LinearToDb(settings.master));
            Mixer.SetFloat(SfxParam, AudioMath.LinearToDb(settings.sfx));
            Mixer.SetFloat(MusicParam, AudioMath.LinearToDb(settings.music));
        }

        static void ApplyScreen(SettingsData settings)
        {
            if (Application.isEditor)
                return;     // the editor's game view owns its size
            var mode = settings.fullscreen ? FullScreenMode.FullScreenWindow : FullScreenMode.Windowed;
            if (settings.width > 0 && settings.height > 0)
                Screen.SetResolution(settings.width, settings.height, mode);
            else
                Screen.fullScreenMode = mode;
        }

        static void ApplyLocale(string code)
        {
            void Select()
            {
                var locale = LocalizationSettings.AvailableLocales.GetLocale(code);
                if (locale != null && LocalizationSettings.SelectedLocale != locale)
                    LocalizationSettings.SelectedLocale = locale;
            }

            var init = LocalizationSettings.InitializationOperation;
            if (init.IsDone) Select();
            else init.Completed += _ => Select();
        }
    }
}
