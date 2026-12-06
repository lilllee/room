using System.Collections;
using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;
using UnityEngine.UIElements;
using Workshop.Audio;
using Workshop.Interaction;
using Workshop.Puzzles;

namespace Workshop.Tests
{
    public class AudioWiringTests : RoomSceneFixture
    {
        readonly List<Sfx> played = new();

        [UnitySetUp]
        public IEnumerator Listen()
        {
            played.Clear();
            AudioService.Played += played.Add;
            yield return null;
        }

        [TearDown]
        public void StopListening() => AudioService.Played -= played.Add;

        static T Find<T>(System.Func<T, bool> match) where T : Object =>
            Object.FindObjectsByType<T>(FindObjectsInactive.Include, FindObjectsSortMode.None).First(match);

        [UnityTest]
        public IEnumerator Pickup_PlaysPickup()
        {
            Find<Pickup>(p => p.item.id == "note1").Click();
            yield return null;
            CollectionAssert.Contains(played, Sfx.Pickup);
        }

        [UnityTest]
        public IEnumerator Examine_PlaysExamine()
        {
            Find<Examinable>(_ => true).Click();
            yield return null;
            CollectionAssert.Contains(played, Sfx.Examine);
        }

        [UnityTest]
        public IEnumerator WrongItem_PlaysWrong()
        {
            Session.State.Inventory.Add("small_key");
            Session.State.Inventory.Select("small_key");
            Find<ItemUseTarget>(t => t.requiredItem == "magnifier").Click();
            yield return null;
            CollectionAssert.Contains(played, Sfx.Wrong);
        }

        [UnityTest]
        public IEnumerator KeyInDrawer_PlaysUnlockAndDrawer()
        {
            Session.State.Inventory.Add("small_key");
            Session.State.Inventory.Select("small_key");
            Find<ItemUseTarget>(t => t.requiredItem == "small_key").Click();
            yield return null;
            CollectionAssert.Contains(played, Sfx.Unlock);
            CollectionAssert.Contains(played, Sfx.DrawerOpen);
        }

        [UnityTest]
        public IEnumerator BookPress_PlaysBookPush()
        {
            Find<SequenceButton>(_ => true).Click();
            yield return null;
            CollectionAssert.Contains(played, Sfx.BookPush);
        }

        [UnityTest]
        public IEnumerator ClockHand_PlaysTick()
        {
            Find<DialPuzzle>(_ => true).AdvanceMinute();
            yield return null;
            CollectionAssert.Contains(played, Sfx.ClockTick);
        }

        [UnityTest]
        public IEnumerator SafeDial_PlaysDialTurn()
        {
            Find<CodeDial>(_ => true).Click();
            yield return null;
            CollectionAssert.Contains(played, Sfx.DialTurn);
        }

        [UnityTest]
        public IEnumerator SolvingPuzzle_PlaysSolve()
        {
            Session.State.SetFlag("p4_clock");
            yield return null;
            CollectionAssert.Contains(played, Sfx.Solve);
        }

        [UnityTest]
        public IEnumerator Escape_PlaysDoorOpen()
        {
            Session.State.SetFlag("door_open");
            yield return null;
            CollectionAssert.Contains(played, Sfx.DoorOpen);
        }

        [UnityTest]
        public IEnumerator HudButton_PlaysUiClick()
        {
            Click(Root.Q<Button>("hint"));
            yield return null;
            CollectionAssert.Contains(played, Sfx.UiClick);
        }

        [UnityTest]
        public IEnumerator Room_StartsAmbience()
        {
            yield return null;
            Assert.IsTrue(AudioService.Instance.AmbiencePlaying);
        }
    }
}
