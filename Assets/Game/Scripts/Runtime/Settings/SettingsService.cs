using System;
using System.IO;
using UnityEngine;
using UnityEngine.Localization.Settings;
using Workshop.Core;

namespace Workshop.Settings
{
    /// <summary>
    /// The player's settings: loaded once at startup and applied immediately on change. The screen is only
    /// touched when its own fields change. Volumes are applied by AudioService, which listens to <see cref="Applied"/>.
    /// </summary>
    public static class SettingsService
    {
        public static string PathOverride;

        static SettingsData current;
        static (int width, int height, bool fullscreen)? appliedScreen;
        static bool unsaved;

        public static SettingsData Current => current ??= Load();

        public static event Action<SettingsData> Applied;
        public static event Action<SettingsData> ScreenApplied;

        static JsonFile<SettingsData> File() =>
            new(PathOverride ?? Path.Combine(Application.persistentDataPath, "settings.json"));

        public static SettingsData Load() => File().LoadOrDefault(() => new SettingsData());

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        static void LoadAtStartup()
        {
            current = null;
            appliedScreen = null;
            unsaved = false;
            Application.quitting -= SaveIfChanged;
            Application.quitting += SaveIfChanged;
            if (!Application.isEditor)
                Apply(Current, save: false);
            unsaved = false;    // loaded from disk, nothing new to write
        }

        /// <summary>
        /// Makes <paramref name="settings"/> current and applies it to screen, audio and language. With
        /// <paramref name="save"/> false the file is written later by <see cref="SaveIfChanged"/> (a slider drag
        /// changes the value many times a second).
        /// </summary>
        public static void Apply(SettingsData settings, bool save = true)
        {
            current = settings;
            var screen = (settings.width, settings.height, settings.fullscreen);
            if (appliedScreen != screen)
            {
                appliedScreen = screen;
                ApplyScreen(settings);
            }
            ApplyLocale(settings.locale);
            if (save)
                Save(settings);
            else
                unsaved = true;
            Applied?.Invoke(settings);
        }

        /// <summary>Writes the current settings if a change has not been saved yet (settings card closed, game quitting).</summary>
        public static void SaveIfChanged()
        {
            if (unsaved && current != null)
                Save(current);
        }

        static void Save(SettingsData settings) => unsaved = !File().TrySave(settings);

        static void ApplyScreen(SettingsData settings)
        {
            ScreenApplied?.Invoke(settings);
            if (Application.isEditor)
                return;     // the editor's game view owns its size
            if (settings.fullscreen)
            {
                if (settings.width > 0 && settings.height > 0)
                    Screen.SetResolution(settings.width, settings.height, FullScreenMode.FullScreenWindow);
                else
                    Screen.fullScreenMode = FullScreenMode.FullScreenWindow;
                return;
            }
            // A window as large as the display hides its title bar under the menu bar or taskbar.
            var size = settings.width > 0 && settings.height > 0
                ? new Vector2Int(settings.width, settings.height)
                : SettingsData.DefaultWindow(Screen.currentResolution.width, Screen.currentResolution.height);
            Screen.SetResolution(size.x, size.y, FullScreenMode.Windowed);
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
