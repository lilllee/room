using System;
using System.Collections.Generic;
using UnityEngine.UIElements;
using Workshop.Content;
using Workshop.Core;

namespace Workshop.UI
{
    /// <summary>Eight slots. Click selects an item to use on the room; double-click opens it in the viewer.</summary>
    public sealed class InventoryBarView
    {
        readonly VisualElement[] slots = new VisualElement[Inventory.Capacity];
        readonly VisualElement[] icons = new VisualElement[Inventory.Capacity];
        readonly HashSet<string> shown = new();
        readonly GameState state;
        readonly RoomDef room;
        readonly Action<ItemDef> open;

        public InventoryBarView(VisualElement container, GameState state, RoomDef room, Action<ItemDef> open)
        {
            this.state = state;
            this.room = room;
            this.open = open;
            container.Clear();
            for (int i = 0; i < slots.Length; i++)
            {
                int index = i;
                slots[i] = new VisualElement();
                slots[i].AddToClassList("slot");
                icons[i] = new VisualElement { pickingMode = PickingMode.Ignore };
                icons[i].AddToClassList("slot-icon");
                slots[i].Add(icons[i]);
                slots[i].RegisterCallback<ClickEvent>(evt => OnClick(index, evt.clickCount));
                container.Add(slots[i]);
            }
            shown.UnionWith(state.Inventory.Items);
            Refresh();
        }

        public void Refresh()
        {
            var inventory = state.Inventory;
            for (int i = 0; i < slots.Length; i++)
            {
                string id = i < inventory.Items.Count ? inventory.Items[i] : null;
                var item = id != null ? room.Item(id) : null;
                slots[i].EnableInClassList("filled", id != null);
                slots[i].EnableInClassList("selected", id != null && id == inventory.Selected);
                icons[i].style.backgroundImage = item != null && item.icon != null
                    ? new StyleBackground(item.icon)
                    : new StyleBackground(StyleKeyword.None);
                if (id != null && shown.Add(id))
                    Pop(icons[i]);
            }
        }

        static void Pop(VisualElement icon)
        {
            icon.AddToClassList("pop");
            icon.schedule.Execute(() => icon.RemoveFromClassList("pop")).StartingIn(30);
        }

        void OnClick(int index, int clickCount)
        {
            var items = state.Inventory.Items;
            if (index >= items.Count)
                return;
            string id = items[index];
            if (clickCount >= 2)
            {
                if (state.Inventory.Selected != id)
                    state.Inventory.Select(id);
                open(room.Item(id));
            }
            else
            {
                state.Inventory.Select(id);
            }
        }
    }
}
