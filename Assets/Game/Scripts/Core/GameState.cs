using System;
using System.Collections.Generic;
using System.Linq;

namespace Workshop.Core
{
    public sealed class GameState
    {
        public const int MaxHintLevel = 3;

        readonly HashSet<string> flags = new();
        readonly Dictionary<string, int> hintLevels = new();

        public GameState()
        {
            Inventory.Changed += RaiseChanged;
        }

        public Inventory Inventory { get; } = new();
        public IReadOnlyCollection<string> Flags => flags;
        public IReadOnlyDictionary<string, int> HintLevels => hintLevels;
        public int TotalHintsUsed => hintLevels.Values.Sum();

        public event Action<string> FlagSet;
        public event Action Changed;

        public bool HasFlag(string id) => flags.Contains(id);

        public bool SetFlag(string id)
        {
            if (!flags.Add(id))
                return false;
            FlagSet?.Invoke(id);
            RaiseChanged();
            return true;
        }

        public int HintLevel(string puzzleId) =>
            hintLevels.TryGetValue(puzzleId, out int level) ? level : 0;

        public int RevealHint(string puzzleId)
        {
            int level = HintLevel(puzzleId);
            if (level >= MaxHintLevel)
                return level;
            hintLevels[puzzleId] = ++level;
            RaiseChanged();
            return level;
        }

        void RaiseChanged() => Changed?.Invoke();
    }
}
