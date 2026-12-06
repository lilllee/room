using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UIElements;
using Workshop.Core;
using Workshop.Settings;

namespace Workshop.UI
{
    /// <summary>Resolution, fullscreen, three volumes and language. Every change applies at once and is saved when the card closes.</summary>
    public sealed class SettingsView
    {
        /// <summary>Only languages whose column in strings.tsv is complete (BuildSettingsTests checks it). Add ("en", "English") once translated.</summary>
        static readonly (string code, string name)[] Languages = { ("ko", "한국어") };

        public static IEnumerable<string> LanguageCodes => Languages.Select(l => l.code);

        readonly Modal modal;
        readonly DropdownField resolution;
        readonly Toggle fullscreen;
        readonly Slider master, sfx, music;
        readonly DropdownField language;
        readonly VisualElement root;
        List<Vector2Int> sizes = new();

        public SettingsView(VisualElement host, VisualTreeAsset tree)
        {
            root = Overlay.Add(host, tree);
            modal = new Modal(root.Q("settings"));
            resolution = root.Q<DropdownField>("resolution");
            fullscreen = root.Q<Toggle>("fullscreen");
            master = root.Q<Slider>("vol-master");
            sfx = root.Q<Slider>("vol-sfx");
            music = root.Q<Slider>("vol-music");
            language = root.Q<DropdownField>("language");
            language.choices = Languages.Select(l => l.name).ToList();
            root.Q("row-language").style.display = Languages.Length > 1 ? DisplayStyle.Flex : DisplayStyle.None;

            resolution.RegisterValueChangedCallback(_ => Change(s =>
            {
                var size = sizes[resolution.index];
                s.width = size.x;
                s.height = size.y;
            }));
            fullscreen.RegisterValueChangedCallback(e => Change(s => s.fullscreen = e.newValue));
            master.RegisterValueChangedCallback(e => Change(s => s.master = e.newValue));
            sfx.RegisterValueChangedCallback(e => Change(s => s.sfx = e.newValue));
            music.RegisterValueChangedCallback(e => Change(s => s.music = e.newValue));
            language.RegisterValueChangedCallback(_ => Change(s => s.locale = Languages[language.index].code));
            root.Q<Button>("settings-close").clicked += Close;
            ApplyText();
        }

        public bool IsOpen => modal.IsOpen;

        Action onClosed;

        /// <summary>Opens the card; <paramref name="closed"/> runs once when it is closed.</summary>
        public void Open(Action closed = null)
        {
            onClosed = closed;
            Fill(SettingsService.Current);
            modal.Open();
        }

        public void Close()
        {
            if (!modal.IsOpen)
                return;
            modal.Close();
            SettingsService.SaveIfChanged();
            var then = onClosed;
            onClosed = null;
            then?.Invoke();
        }

        public void ApplyText()
        {
            Localized.Bind(root.Q<Label>("settings-title"), "ui.settings");
            Localized.Bind(root.Q<Label>("label-resolution"), "ui.resolution");
            Localized.Bind(root.Q<Label>("label-fullscreen"), "ui.fullscreen");
            Localized.Bind(root.Q<Label>("label-master"), "ui.vol_master");
            Localized.Bind(root.Q<Label>("label-sfx"), "ui.vol_sfx");
            Localized.Bind(root.Q<Label>("label-music"), "ui.vol_music");
            Localized.Bind(root.Q<Label>("label-language"), "ui.language");
            Localized.Bind(root.Q<Button>("settings-close"), "ui.close");
        }

        void Fill(SettingsData s)
        {
            var currentSize = s.width > 0 ? new Vector2Int(s.width, s.height) : new Vector2Int(Screen.width, Screen.height);
            sizes = Screen.resolutions.Select(r => new Vector2Int(r.width, r.height))
                .Append(currentSize)
                .Distinct()
                .OrderByDescending(v => v.x * v.y)
                .ToList();
            resolution.choices = sizes.Select(v => $"{v.x} × {v.y}").ToList();
            resolution.SetValueWithoutNotify(resolution.choices[sizes.IndexOf(currentSize)]);
            fullscreen.SetValueWithoutNotify(s.fullscreen);
            master.SetValueWithoutNotify(s.master);
            sfx.SetValueWithoutNotify(s.sfx);
            music.SetValueWithoutNotify(s.music);
            int lang = Array.FindIndex(Languages, l => l.code == s.locale);
            language.SetValueWithoutNotify(language.choices[Mathf.Max(0, lang)]);
        }

        static void Change(Action<SettingsData> edit)
        {
            var settings = JsonUtility.FromJson<SettingsData>(JsonUtility.ToJson(SettingsService.Current));
            edit(settings);
            SettingsService.Apply(settings, save: false);
        }
    }
}
