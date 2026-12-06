using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Workshop.Core;

namespace Workshop.Content
{
    [CreateAssetMenu(menuName = "Workshop/Room")]
    public sealed class RoomDef : ScriptableObject
    {
        public string id;
        /// <summary>Puzzles in the order the player is expected to solve them; drives the hint panel.</summary>
        public PuzzleDef[] puzzles;
        public string escapeFlag;
        public ItemDef[] items;

        public IReadOnlyList<PuzzleStep> Steps =>
            puzzles.Select(p => new PuzzleStep(p.id, p.solvedFlag)).ToList();

        public ItemDef Item(string itemId) => items.FirstOrDefault(i => i.id == itemId);
    }
}
