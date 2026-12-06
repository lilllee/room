using System;
using System.Collections.Generic;

namespace Workshop.Core
{
    public sealed class Inventory
    {
        public const int Capacity = 8;

        readonly List<string> items = new();

        public IReadOnlyList<string> Items => items;
        public string Selected { get; private set; }

        public event Action Changed;

        public bool Contains(string id) => items.Contains(id);

        public bool Add(string id)
        {
            if (items.Count >= Capacity || items.Contains(id))
                return false;
            items.Add(id);
            Changed?.Invoke();
            return true;
        }

        public bool Remove(string id)
        {
            if (!items.Remove(id))
                return false;
            if (Selected == id)
                Selected = null;
            Changed?.Invoke();
            return true;
        }

        /// <summary>Selects a held item; selecting the current item, or null, clears the selection.</summary>
        public void Select(string id)
        {
            if (id != null && !items.Contains(id))
                return;
            string next = id == Selected ? null : id;
            if (next == Selected)
                return;
            Selected = next;
            Changed?.Invoke();
        }
    }
}
