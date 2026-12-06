using System;
using System.Collections.Generic;

namespace Workshop.Core
{
    [Serializable]
    public sealed class HintEntry
    {
        public string puzzleId;
        public int level;
    }

    [Serializable]
    public sealed class SaveData
    {
        public int version = 1;
        public List<string> flags = new();
        public List<string> items = new();
        public List<HintEntry> hints = new();
    }

    public static class SaveSerializer
    {
        public static SaveData Capture(GameState state)
        {
            var data = new SaveData();
            data.flags.AddRange(state.Flags);
            data.items.AddRange(state.Inventory.Items);
            foreach (var pair in state.HintLevels)
                data.hints.Add(new HintEntry { puzzleId = pair.Key, level = pair.Value });
            return data;
        }

        public static GameState Restore(SaveData data)
        {
            var state = new GameState();
            foreach (string flag in data.flags) state.SetFlag(flag);
            foreach (string item in data.items) state.Inventory.Add(item);
            foreach (var hint in data.hints)
                for (int i = 0; i < hint.level; i++)
                    state.RevealHint(hint.puzzleId);
            return state;
        }
    }
}
