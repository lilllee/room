using System.Collections;
using System.IO;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;
using Workshop.Interaction;
using Workshop.Puzzles;

namespace Workshop.Tests
{
    public class InteractionTests : SessionFixture
    {
        ItemUseTarget Drawer()
        {
            var drawer = Spawn<ItemUseTarget>("Drawer");
            drawer.requiredItem = "small_key";
            drawer.successFlag = "p2_drawer";
            drawer.lockedText = Text("obj.drawer_locked");
            drawer.successText = Text("obj.drawer_open");
            return drawer;
        }

        [UnityTest]
        public IEnumerator Pickup_AddsItem_SetsGotFlag_Hides()
        {
            var pickup = Spawn<Pickup>("Key");
            pickup.item = Item("small_key");
            yield return null;

            pickup.Click();

            Assert.IsTrue(Session.State.Inventory.Contains("small_key"));
            Assert.IsTrue(Session.State.HasFlag("got_small_key"));
            Assert.IsFalse(pickup.gameObject.activeSelf);
        }

        [UnityTest]
        public IEnumerator Pickup_AlreadyTaken_HiddenOnLoad()
        {
            Session.State.SetFlag("got_small_key");
            var pickup = Spawn<Pickup>("Key");
            pickup.item = Item("small_key");
            yield return null;

            Assert.IsFalse(pickup.gameObject.activeSelf);
        }

        [UnityTest]
        public IEnumerator ItemUseTarget_NoItemSelected_ShowsLockedText()
        {
            var drawer = Drawer();
            yield return null;

            drawer.Click();

            Assert.AreEqual("obj.drawer_locked", LastMessage);
        }

        [UnityTest]
        public IEnumerator ItemUseTarget_WrongItem_ShowsWrongMsg_KeepsItem_ClearsSelection()
        {
            var drawer = Drawer();
            Session.State.Inventory.Add("magnifier");
            Session.State.Inventory.Select("magnifier");
            yield return null;

            drawer.Click();

            Assert.AreEqual("msg.wrong_item", LastMessage);
            Assert.IsTrue(Session.State.Inventory.Contains("magnifier"));
            Assert.IsNull(Session.State.Inventory.Selected);
            Assert.IsFalse(Session.State.HasFlag("p2_drawer"));
        }

        [UnityTest]
        public IEnumerator ItemUseTarget_Correct_Consumes_SetsFlag()
        {
            var drawer = Drawer();
            int successes = 0;
            drawer.onSuccess.AddListener(() => successes++);
            Session.State.Inventory.Add("small_key");
            Session.State.Inventory.Select("small_key");
            yield return null;

            drawer.Click();

            Assert.IsTrue(Session.State.HasFlag("p2_drawer"));
            Assert.IsFalse(Session.State.Inventory.Contains("small_key"));
            Assert.AreEqual("obj.drawer_open", LastMessage);
            Assert.AreEqual(1, successes);
        }

        [UnityTest]
        public IEnumerator ItemUse_WhenAutosaveFails_StillSolvesAndConsumes()
        {
            // A folder where the save file should be makes every autosave fail (a locked file, a full disk).
            GameSession.SavePathOverride = Path.Combine(Application.temporaryCachePath, "PlayModeTests", "blocked");
            Directory.CreateDirectory(GameSession.SavePathOverride);
            StartSession(continueSave: false);
            var drawer = Drawer();
            yield return null;

            Session.State.Inventory.Add("small_key");
            Session.State.Inventory.Select("small_key");
            drawer.Click();

            Assert.IsTrue(Session.State.HasFlag("p2_drawer"), "the drawer opens");
            Assert.IsFalse(Session.State.Inventory.Contains("small_key"));
        }

        [UnityTest]
        public IEnumerator Shake_Overlapping_ReturnsToRest()
        {
            var safe = Spawn<Examinable>("Safe");
            var rest = new Vector3(1f, 2f, 3f);
            safe.transform.localPosition = rest;
            yield return null;

            for (int i = 0; i < 4; i++)
            {
                Feedback.Shake(safe);
                yield return new WaitForSeconds(0.05f);
            }
            yield return new WaitForSeconds(0.6f);

            Assert.Less(Vector3.Distance(rest, safe.transform.localPosition), 1e-5f, "quick wrong answers leave it where it was");
        }

        [UnityTest]
        public IEnumerator ItemUseTarget_RepeatOnClick_ReplaysWhenSolved()
        {
            var musicBox = Spawn<ItemUseTarget>("MusicBox");
            musicBox.requiredItem = "crank";
            musicBox.successFlag = "p5_musicbox";
            musicBox.repeatOnClick = true;
            int plays = 0;
            musicBox.onSuccess.AddListener(() => plays++);
            Session.State.SetFlag("p5_musicbox");
            yield return null;

            musicBox.Click();

            Assert.AreEqual(1, plays);
        }

        [UnityTest]
        public IEnumerator FlagVisibility_AppliesOnLoad()
        {
            Session.State.SetFlag("secret_open");
            var visibility = Spawn<FlagVisibility>("Secret");
            var target = new GameObject("Compartment");
            target.transform.SetParent(visibility.transform);
            target.SetActive(false);
            visibility.showWhen = "secret_open";
            visibility.targets = new[] { target };
            yield return null;

            Assert.IsTrue(target.activeSelf);
        }

        [UnityTest]
        public IEnumerator FlagVisibility_RevealsWhenFlagSet()
        {
            var visibility = Spawn<FlagVisibility>("Secret");
            var target = new GameObject("Compartment");
            target.transform.SetParent(visibility.transform);
            visibility.showWhen = "secret_open";
            visibility.targets = new[] { target };
            yield return null;
            Assert.IsFalse(target.activeSelf);

            Session.State.SetFlag("secret_open");

            Assert.IsTrue(target.activeSelf);
        }

        [UnityTest]
        public IEnumerator Sequence_WrongOrder_CanRetryAndSolve()
        {
            var puzzle = Spawn<SequencePuzzle>("Books");
            puzzle.puzzle = Puzzle("p1", "p1_books");
            puzzle.answer = new[] { "book_sun", "book_wave", "book_tree", "book_moon" };
            puzzle.wrongText = Text("obj.books_wrong");
            var books = new SequenceButton[4];
            for (int i = 0; i < 4; i++)
            {
                books[i] = Spawn<SequenceButton>(puzzle.answer[i]);
                books[i].id = puzzle.answer[i];
                books[i].owner = puzzle;
            }
            yield return null;

            books[1].Click();
            Assert.AreEqual("obj.books_wrong", LastMessage);

            foreach (var book in books) book.Click();

            Assert.IsTrue(Session.State.HasFlag("p1_books"));
            Assert.IsTrue(books[0].IsPressed);
        }

        [UnityTest]
        public IEnumerator Dial_SolvingAt1015_SetsFlag()
        {
            var dial = Spawn<DialPuzzle>("Clock");
            dial.puzzle = Puzzle("p4", "p4_clock");
            dial.hourHand = new GameObject("Hour").transform;
            dial.minuteHand = new GameObject("Minute").transform;
            yield return null;

            for (int i = 0; i < 3; i++) dial.AdvanceHour();
            for (int i = 0; i < 7; i++) dial.AdvanceMinute();

            Assert.IsTrue(Session.State.HasFlag("p4_clock"));
            Assert.AreEqual(10, dial.Hour);
            Assert.AreEqual(15, dial.Minute);
            Object.DestroyImmediate(dial.hourHand.gameObject);
            Object.DestroyImmediate(dial.minuteHand.gameObject);
        }

        [UnityTest]
        public IEnumerator CodeLock_RightCodeOpens_WrongResets()
        {
            var safe = Spawn<CodeLockPuzzle>("Safe");
            safe.puzzle = Puzzle("p6", "p6_safe");
            safe.wrongText = Text("obj.safe_wrong");
            yield return null;

            safe.Cycle(0);
            safe.TryOpen();
            Assert.AreEqual("obj.safe_wrong", LastMessage);
            CollectionAssert.AreEqual(new[] { 0, 0, 0, 0 }, safe.Current);

            for (int i = 0; i < 2; i++) safe.Cycle(0);
            safe.Cycle(1);
            for (int i = 0; i < 3; i++) safe.Cycle(2);
            safe.TryOpen();

            Assert.IsTrue(Session.State.HasFlag("p6_safe"));
        }

        [UnityTest]
        public IEnumerator Session_ContinueRestoresInventoryAndFlags()
        {
            Session.State.SetFlag("p1_books");
            Session.State.Inventory.Add("small_key");
            Session.State.RevealHint("p2");
            yield return null;

            StartSession(continueSave: true);

            Assert.IsTrue(Session.State.HasFlag("p1_books"));
            Assert.IsTrue(Session.State.Inventory.Contains("small_key"));
            Assert.AreEqual(1, Session.State.HintLevel("p2"));
        }

        [UnityTest]
        public IEnumerator Session_NewGame_IgnoresExistingSave()
        {
            Session.State.SetFlag("p1_books");
            yield return null;

            StartSession(continueSave: false);

            Assert.IsFalse(Session.State.HasFlag("p1_books"));
        }

        [UnityTest]
        public IEnumerator Session_EscapeFlag_DeletesSaveAndRaisesEscaped()
        {
            var room = ScriptableObject.CreateInstance<Content.RoomDef>();
            room.escapeFlag = "door_open";
            Session.Room = room;
            bool escaped = false;
            Session.Escaped += () => escaped = true;
            Session.State.SetFlag("p1_books");
            yield return null;

            Session.State.SetFlag("door_open");

            Assert.IsTrue(escaped);
            Assert.IsFalse(GameSession.HasSave);
            Object.DestroyImmediate(room);
        }

        static readonly int EmissionColor = Shader.PropertyToID("_EmissionColor");

        /// <summary>The emission a material slot renders with: a per-material property block replaces the renderer's.</summary>
        static Color SlotEmission(Renderer renderer, int index)
        {
            var block = new MaterialPropertyBlock();
            renderer.GetPropertyBlock(block, index);
            if (block.isEmpty)
                renderer.GetPropertyBlock(block);
            return block.HasColor(EmissionColor) ? block.GetColor(EmissionColor)
                : renderer.sharedMaterials[index].GetColor(EmissionColor);
        }

        static void AssertColor(Color expected, Color actual, string message)
        {
            Assert.AreEqual(expected.r, actual.r, 1e-4f, message + $" (expected {expected}, got {actual})");
            Assert.AreEqual(expected.g, actual.g, 1e-4f, message + $" (expected {expected}, got {actual})");
            Assert.AreEqual(expected.b, actual.b, 1e-4f, message + $" (expected {expected}, got {actual})");
        }

        [UnityTest]
        public IEnumerator Highlight_MultiMaterialRenderer_KeepsEachSlotsEmission()
        {
#if UNITY_EDITOR
            var walnut = UnityEditor.AssetDatabase.LoadAssetAtPath<Material>("Assets/Game/Art/Materials/walnut.mat");
            var bulb = UnityEditor.AssetDatabase.LoadAssetAtPath<Material>("Assets/Game/Art/Materials/bulb.mat");
#else
            Material walnut = null, bulb = null;
            Assert.Ignore("loads the kit materials through the editor's AssetDatabase");
#endif
            Assert.IsNotNull(walnut);
            Assert.IsNotNull(bulb);
            var walnutGlow = walnut.GetColor(EmissionColor);
            var bulbGlow = bulb.GetColor(EmissionColor);
            Assert.Greater(bulbGlow.maxColorComponent, 1f, "the bulb material glows");

            // One renderer, two slots: a lamp shade in walnut around its glowing bulb.
            var renderer = Spawn<MeshRenderer>("Lamp");
            renderer.sharedMaterials = new[] { walnut, bulb };
            var highlight = renderer.gameObject.AddComponent<Highlight>();
            yield return null;

            highlight.Set(true);
            Assert.Greater(SlotEmission(renderer, 0).r, walnutGlow.r, "hovering brightens the walnut slot");
            Assert.Greater(SlotEmission(renderer, 1).r, bulbGlow.r, "hovering brightens the bulb from its own glow");

            highlight.Set(false);
            AssertColor(walnutGlow, SlotEmission(renderer, 0), "slot 0 returns to walnut's emission");
            AssertColor(bulbGlow, SlotEmission(renderer, 1), "slot 1 keeps the bulb's emission after the hover");
        }

        [UnityTest]
        public IEnumerator Examinable_AfterChangeFlag_ShowsChangedDescription()
        {
            var clock = Spawn<Examinable>("Clock");
            clock.description = Text("obj.clock");
            clock.changedWhen = "p4_clock";
            clock.changedDescription = Text("obj.clock_solved");
            yield return null;

            clock.Click();
            Assert.AreEqual("obj.clock", LastMessage);

            Session.State.SetFlag("p4_clock");
            clock.Click();
            Assert.AreEqual("obj.clock_solved", LastMessage);
        }
    }
}
