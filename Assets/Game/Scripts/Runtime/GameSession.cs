using System;
using System.IO;
using UnityEngine;
using UnityEngine.Localization;
using Workshop.Content;
using Workshop.Core;

namespace Workshop
{
    /// <summary>
    /// Owns the running game's state for the room scene: starts a new game or continues the save,
    /// autosaves on every change, and announces the escape.
    /// </summary>
    [DefaultExecutionOrder(-100)]
    public sealed class GameSession : MonoBehaviour
    {
        /// <summary>Set by the title screen before loading the room.</summary>
        public static bool PendingContinue;
        public static string SavePathOverride;

        [SerializeField] RoomDef room;

        JsonFile<SaveData> saveFile;
        bool escaped;

        public static GameSession Current { get; private set; }
        public static bool HasSave => SaveFile().Exists;

        public RoomDef Room
        {
            get => room;
            set => room = value;
        }

        public GameState State { get; private set; }

        public event Action<LocalizedString> Message;
        public event Action Escaped;

        static JsonFile<SaveData> SaveFile() =>
            new(SavePathOverride ?? Path.Combine(Application.persistentDataPath, "save.json"));

        void Awake()
        {
            Current = this;
            saveFile = SaveFile();
            State = PendingContinue
                ? SaveSerializer.Restore(saveFile.LoadOrDefault(() => new SaveData()))
                : new GameState();
            PendingContinue = false;
            State.Changed += Autosave;
            State.FlagSet += OnFlagSet;
        }

        void OnDestroy()
        {
            if (Current == this)
                Current = null;
        }

        public void Say(LocalizedString text)
        {
            if (text != null && !text.IsEmpty)
                Message?.Invoke(text);
        }

        /// <summary>A failed write is logged and retried on the next change; play never stops for the disk.</summary>
        void Autosave()
        {
            if (!escaped)
                saveFile.TrySave(SaveSerializer.Capture(State));
        }

        void OnFlagSet(string flag)
        {
            if (room == null || flag != room.escapeFlag)
                return;
            escaped = true;
            saveFile.Delete();
            Escaped?.Invoke();
        }
    }
}
