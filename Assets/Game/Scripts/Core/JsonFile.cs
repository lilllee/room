using System;
using System.IO;
using UnityEngine;

namespace Workshop.Core
{
    /// <summary>
    /// A JSON-serialized value on disk. Writes are atomic (temp file then replace);
    /// an unreadable file is moved aside to ".bak" so a corrupt save never blocks the game.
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

            T value = null;
            try
            {
                value = JsonUtility.FromJson<T>(File.ReadAllText(path));
            }
            catch (ArgumentException) { }

            if (value != null)
                return value;

            Debug.LogWarning($"Unreadable file moved aside: {path}");
            File.Copy(path, path + ".bak", overwrite: true);
            File.Delete(path);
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

        public void Delete()
        {
            if (Exists)
                File.Delete(path);
        }
    }
}
