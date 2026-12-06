using System;
using System.Linq;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEngine;
using Workshop.Audio;

namespace Workshop.EditorTools
{
    /// <summary>Sets import options on the generated WAVs and fills the AudioLibrary asset from them.</summary>
    public static class AudioBuilder
    {
        public const string Folder = "Assets/Game/Audio";
        public const string LibraryPath = Folder + "/AudioLibrary.asset";

        public static AudioLibrary Build()
        {
            AssetDatabase.Refresh();
            var library = AssetDatabase.LoadAssetAtPath<AudioLibrary>(LibraryPath);
            if (library == null)
            {
                library = ScriptableObject.CreateInstance<AudioLibrary>();
                AssetDatabase.CreateAsset(library, LibraryPath);
            }

            library.effects = Enum.GetValues(typeof(Sfx)).Cast<Sfx>()
                .Select(sfx => Clip(FileName(sfx), AudioClipLoadType.DecompressOnLoad))
                .ToArray();
            library.musicBox = Clip("music_box", AudioClipLoadType.CompressedInMemory);
            library.ambience = Clip("ambience", AudioClipLoadType.Streaming);
            EditorUtility.SetDirty(library);
            AssetDatabase.SaveAssets();
            Debug.Log($"[Audio] {library.effects.Count(c => c != null)}/{library.effects.Length} effects.");
            return library;
        }

        /// <summary>UiHover → ui_hover.</summary>
        public static string FileName(Sfx sfx) => Regex.Replace(sfx.ToString(), "(?<!^)([A-Z])", "_$1").ToLowerInvariant();

        static AudioClip Clip(string name, AudioClipLoadType loadType)
        {
            string path = $"{Folder}/{name}.wav";
            var importer = AssetImporter.GetAtPath(path) as AudioImporter;
            if (importer == null)
            {
                Debug.LogWarning($"[Audio] Missing {path}; run python3 tools/gen_audio.py {Folder}");
                return null;
            }
            var settings = importer.defaultSampleSettings;
            if (settings.loadType != loadType)
            {
                settings.loadType = loadType;
                settings.compressionFormat = loadType == AudioClipLoadType.DecompressOnLoad
                    ? AudioCompressionFormat.PCM
                    : AudioCompressionFormat.Vorbis;
                settings.quality = 0.7f;
                importer.defaultSampleSettings = settings;
                importer.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<AudioClip>(path);
        }
    }
}
