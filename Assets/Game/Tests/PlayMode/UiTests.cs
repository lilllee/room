using System.Collections;
using System.Linq;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;
using UnityEngine.UIElements;
using Workshop.Interaction;

namespace Workshop.Tests
{
    public class UiTests : RoomSceneFixture
    {
        [UnityTest]
        public IEnumerator Message_ShowsLocalizedKoreanText()
        {
            Session.Say(Texts.Get("obj.coat"));
            yield return Frames(5);

            var message = Root.Q<Label>("message");
            Assert.AreEqual("기름 얼룩이 밴 작업복. 주머니는 비어 있다.", message.text);
            Assert.IsTrue(message.ClassListContains("visible"));
        }

        [UnityTest]
        public IEnumerator Message_HidesOnNextClick()
        {
            Session.Say(Texts.Get("obj.coat"));
            yield return null;

            Hud.OnPointerPressed();

            Assert.IsFalse(Root.Q<Label>("message").ClassListContains("visible"));
        }

        [UnityTest]
        public IEnumerator PickedItem_AppearsInSlotWithIcon()
        {
            Session.State.Inventory.Add("small_key");
            yield return null;

            var slot = Root.Query<VisualElement>(className: "slot").AtIndex(0);
            Assert.IsTrue(slot.ClassListContains("filled"));
            Assert.IsNotNull(slot.Q(className: "slot-icon").resolvedStyle.backgroundImage.sprite);
        }

        [UnityTest]
        public IEnumerator SelectingSlot_SetsInventorySelected()
        {
            Session.State.Inventory.Add("small_key");
            yield return null;
            var slot = Root.Query<VisualElement>(className: "slot").AtIndex(0);

            Click(slot);

            Assert.AreEqual("small_key", Session.State.Inventory.Selected);
            Assert.IsTrue(slot.ClassListContains("selected"));
        }

        [UnityTest]
        public IEnumerator DoubleClickingNote_OpensReader_WithBodyText()
        {
            Session.State.Inventory.Add("note1");
            yield return null;
            var slot = Root.Query<VisualElement>(className: "slot").AtIndex(0);

            Click(slot);
            Click(slot, clickCount: 2);
            yield return Frames(5);

            Assert.IsTrue(Root.Q("item-viewer").ClassListContains("open"));
            StringAssert.StartsWith("해가 뜨면 일을 시작했고,", Root.Q<Label>("viewer-body").text);
            Assert.IsTrue(InteractionController.PointerBlocked(), "world clicks are blocked while reading");
        }

        [UnityTest]
        public IEnumerator HintPanel_ShowsCurrentPuzzleHints_AndReveals()
        {
            Click(Root.Q<Button>("hint"));
            yield return null;
            Assert.IsTrue(Root.Q("hint-panel").ClassListContains("open"));
            Assert.AreEqual(0, Root.Query<Label>(className: "hint-line").ToList().Count);

            Click(Root.Q<Button>("hint-more"));
            yield return Frames(5);

            Assert.AreEqual(1, Session.State.HintLevel("p1"));
            var lines = Root.Query<Label>(className: "hint-line").ToList();
            Assert.AreEqual(1, lines.Count);
            Assert.AreEqual("바닥에 떨어진 쪽지에 하루의 순서가 적혀 있다.", lines[0].text);
        }

        [UnityTest]
        public IEnumerator HintPanel_AfterThreeHints_DisablesMore()
        {
            Click(Root.Q<Button>("hint"));
            for (int i = 0; i < 4; i++) Click(Root.Q<Button>("hint-more"));
            yield return Frames(5);

            Assert.AreEqual(3, Session.State.HintLevel("p1"));
            Assert.IsFalse(Root.Q<Button>("hint-more").enabledSelf);
        }

        [UnityTest]
        public IEnumerator Arrows_HiddenInZoomExceptBack()
        {
            Assert.AreEqual(DisplayStyle.Flex, Root.Q("nav-left").resolvedStyle.display);
            Assert.AreEqual(DisplayStyle.None, Root.Q("nav-back").resolvedStyle.display);

            Views.GoTo("zoom_clock");
            yield return new WaitForSeconds(0.6f);

            Assert.AreEqual(DisplayStyle.None, Root.Q("nav-left").resolvedStyle.display);
            Assert.AreEqual(DisplayStyle.None, Root.Q("nav-right").resolvedStyle.display);
            Assert.AreEqual(DisplayStyle.Flex, Root.Q("nav-back").resolvedStyle.display);
        }

        [UnityTest]
        public IEnumerator NavArrow_TurnsToNextWall_WithFade()
        {
            Click(Root.Q<Button>("nav-right"));
            Assert.IsTrue(Views.IsTransitioning, "wall turns fade through the screen fader");
            yield return new WaitForSeconds(0.7f);

            Assert.AreEqual("wall_e", Views.CurrentId);
            Assert.AreEqual(0f, Root.Q("fader").resolvedStyle.opacity, 0.01f);
        }

        [UnityTest]
        public IEnumerator ClickOnInventorySlot_DoesNotClickWorldBehind()
        {
            yield return Frames(2);
            var slot = Root.Query<VisualElement>(className: "slot").AtIndex(3);
            var blocker = Hud.Blocker;

            Assert.IsTrue(blocker.IsOverUi(ScreenCenterOf(slot)), "slot blocks the world");
            Assert.IsFalse(blocker.IsOverUi(new Vector2(Screen.width / 2f, Screen.height / 2f)), "open room does not");
        }
    }
}
