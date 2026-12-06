using NUnit.Framework;
using Workshop.Core;

namespace Workshop.Tests
{
    public class InventoryTests
    {
        [Test]
        public void Add_FullInventory_ReturnsFalse()
        {
            var inventory = new Inventory();
            for (int i = 0; i < Inventory.Capacity; i++)
                Assert.IsTrue(inventory.Add("item" + i));

            Assert.IsFalse(inventory.Add("overflow"));
            Assert.AreEqual(Inventory.Capacity, inventory.Items.Count);
        }

        [Test]
        public void Add_Duplicate_ReturnsFalse()
        {
            var inventory = new Inventory();
            inventory.Add("key");

            Assert.IsFalse(inventory.Add("key"));
            Assert.AreEqual(1, inventory.Items.Count);
        }

        [Test]
        public void Remove_SelectedItem_ClearsSelection()
        {
            var inventory = new Inventory();
            inventory.Add("key");
            inventory.Select("key");

            Assert.IsTrue(inventory.Remove("key"));
            Assert.IsNull(inventory.Selected);
            Assert.IsFalse(inventory.Contains("key"));
        }

        [Test]
        public void Select_SameItemTwice_Deselects()
        {
            var inventory = new Inventory();
            inventory.Add("key");
            inventory.Select("key");
            inventory.Select("key");

            Assert.IsNull(inventory.Selected);
        }

        [Test]
        public void Select_ItemNotHeld_Ignored()
        {
            var inventory = new Inventory();
            inventory.Select("ghost");

            Assert.IsNull(inventory.Selected);
        }

        [Test]
        public void Changed_FiresOnAddRemoveAndSelect()
        {
            var inventory = new Inventory();
            int count = 0;
            inventory.Changed += () => count++;

            inventory.Add("key");
            inventory.Select("key");
            inventory.Remove("key");

            Assert.AreEqual(3, count);
        }
    }
}
