using System.Collections;
using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;
using Workshop.Audio;
using Workshop.Interaction;
using Workshop.Puzzles;

namespace Workshop.Tests
{
    /// <summary>Clicks routed through the room's own InteractionController, as the player's mouse does.</summary>
    public class RoomInteractionTests : RoomSceneFixture
    {
        static readonly int EmissionColor = Shader.PropertyToID("_EmissionColor");

        readonly List<string> said = new();
        readonly List<Sfx> played = new();
        InteractionController controller;

        [UnitySetUp]
        public IEnumerator Listen()
        {
            said.Clear();
            played.Clear();
            controller = Object.FindFirstObjectByType<InteractionController>();
            Session.Message += text => said.Add(text.TableEntryReference.Key);
            AudioService.Played += played.Add;
            yield return null;
        }

        [TearDown]
        public void StopListening() => AudioService.Played -= played.Add;

        void HoldSelected(string item)
        {
            Session.State.Inventory.Add(item);
            Session.State.Inventory.Select(item);
        }

        [UnityTest]
        public IEnumerator WrongItem_OnAnExaminable_SaysCantUse_ClearsSelection()
        {
            var watch = GameObject.Find("pocket_watch").GetComponent<Examinable>();
            HoldSelected("magnifier");
            yield return null;

            controller.ClickFor(watch);

            Assert.AreEqual("msg.wrong_item", said.LastOrDefault());
            CollectionAssert.Contains(played, Sfx.Wrong);
            Assert.IsNull(Session.State.Inventory.Selected);
            Assert.IsTrue(Session.State.Inventory.Contains("magnifier"));
        }

        [UnityTest]
        public IEnumerator WrongItem_OnABook_DoesNotPressIt()
        {
            var book = Object.FindFirstObjectByType<SequenceButton>();
            HoldSelected("magnifier");
            yield return null;

            controller.ClickFor(book);

            Assert.IsFalse(book.IsPressed);
            Assert.AreEqual("msg.wrong_item", said.LastOrDefault());
            Assert.IsNull(Session.State.Inventory.Selected);
        }

        [UnityTest]
        public IEnumerator SelectedItem_OnAZoomRegion_ZoomsAndKeepsIt()
        {
            Views.GoTo("wall_s");
            yield return new WaitForSeconds(1f);
            var desk = Object.FindObjectsByType<Interactable>(FindObjectsInactive.Exclude, FindObjectsSortMode.None)
                .First(i => i.zoomView == "zoom_desk");
            HoldSelected("crank");

            controller.ClickFor(desk);
            yield return new WaitForSeconds(1f);

            Assert.AreEqual("zoom_desk", Views.CurrentId);
            Assert.AreEqual("crank", Session.State.Inventory.Selected);
        }

        MusicBoxDisplay QuickMusicBox()
        {
            var display = Object.FindFirstObjectByType<MusicBoxDisplay>();
            display.interval = 0.4f;
            display.litTime = 0.3f;
            return display;
        }

        static int[] LitSymbols(MusicBoxDisplay display)
        {
            var block = new MaterialPropertyBlock();
            return Enumerable.Range(0, display.symbolLamps.Length).Where(i =>
            {
                display.symbolLamps[i].GetPropertyBlock(block);
                return block.GetColor(EmissionColor).maxColorComponent > 1f;
            }).ToArray();
        }

        [UnityTest]
        public IEnumerator MusicBox_HoverDuringTheTune_KeepsOnlyTheLitSymbol()
        {
            var display = QuickMusicBox();
            var highlight = display.GetComponent<Highlight>();
            display.Play();
            yield return null;
            var first = new[] { Symbols.SafeCode[0] };

            highlight.Set(true);
            CollectionAssert.AreEqual(first, LitSymbols(display), "hovering the box keeps the clue readable");

            highlight.Set(false);
            CollectionAssert.AreEqual(first, LitSymbols(display), "leaving the box keeps the clue lit");
        }

        [UnityTest]
        public IEnumerator MusicBox_ReplayMidTune_LightsOnlyTheFirstSymbol()
        {
            var display = QuickMusicBox();
            display.Play();
            for (float t = 0; t < 3f && !LitSymbols(display).Contains(Symbols.SafeCode[1]); t += Time.deltaTime)
                yield return null;
            Assert.Contains(Symbols.SafeCode[1], LitSymbols(display), "the second symbol lit");

            display.Play();

            CollectionAssert.AreEqual(new[] { Symbols.SafeCode[0] }, LitSymbols(display));
        }
    }
}
