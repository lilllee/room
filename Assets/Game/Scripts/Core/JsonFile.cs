using System;
using System.IO;
using UnityEngine;

namespace Workshop.Core
{
    /// <summary>
    /// A JSON-serialized value on disk. Writes are atomic (temp file then replace);
    /// a corrupt file is moved aside to ".bak" and a file the game may not read is skipped,
    /// so a bad save never blocks the game.
    /// </summary>
    public sealed class JsonFile<T> where T : class
    {
        readonly string path;

        public JsonFile(string path) => this.path = path;

        public bool Exists => File.Exists(path);

        public T LoadOrDefault(Func<T> fallback)
        {
            if (!Exists)
                return fallback();

            string json;
            try
            {
                json = File.ReadAllText(path);
            }
            catch (Exception e) when (e is IOException || e is UnauthorizedAccessException)
            {
                Debug.LogWarning($"Could not read {path}, using defaults: {e.Message}");
                return fallback();
            }

            T value = null;
            try
            {
                value = JsonUtility.FromJson<T>(json);
            }
            catch (ArgumentException) { }

            if (value != null)
                return value;

            try
            {
                File.Copy(path, path + ".bak", overwrite: true);
                File.Delete(path);
                Debug.LogWarning($"Corrupt file moved aside: {path}");
            }
            catch (Exception e) when (e is IOException || e is UnauthorizedAccessException)
            {
                Debug.LogWarning($"Corrupt file could not be moved aside: {path}: {e.Message}");
            }
            return fallback();
        }

        public void Save(T value)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            string temp = path + ".tmp";
            File.WriteAllText(temp, JsonUtility.ToJson(value, prettyPrint: true));
            if (Exists)
                File.Replace(temp, path, null);
            else
                File.Move(temp, path);
        }

        /// <summary>Saves, or logs and returns false when the disk refuses (locked file, full disk, permissions).</summary>
        public bool TrySave(T value)
        {
            try
            {
                Save(value);
                return true;
            }
            catch (Exception e) when (e is IOException || e is UnauthorizedAccessException)
            {
                Debug.LogWarning($"Could not save {path}: {e.Message}");
                return false;
            }
        }

        public void Delete()
        {
            if (Exists)
                File.Delete(path);
        }
    }
}
