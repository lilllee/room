using System.Collections;
using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;
using Workshop.Interaction;
using Workshop.Puzzles;
using Workshop.View;

namespace Workshop.Tests
{
    public class ViewTests : SessionFixture
    {
        ViewController views;
        InteractionController input;

        ViewPoint View(string id, string parent = "", string left = "", string right = "")
        {
            var view = Spawn<ViewPoint>(id);
            view.id = id;
            view.parentId = parent;
            view.leftId = left;
            view.rightId = right;
            return view;
        }

        IEnumerator BuildRoom()
        {
            View("wall_n", left: "wall_w", right: "wall_e");
            View("wall_e", left: "wall_n", right: "wall_s");
            View("wall_s", left: "wall_e", right: "wall_w");
            View("wall_w", left: "wall_s", right: "wall_n");
            View("zoom_clock", parent: "wall_n").transform.position = new Vector3(0, 1, 2);
            var cam = Spawn<Camera>("Camera");
            views = Spawn<ViewController>("Views");
            views.cam = cam;
            input = Spawn<InteractionController>("Input");
            input.views = views;
            yield return null;
        }

        [UnityTest]
        public IEnumerator Start_SnapsToNorthWall()
        {
            yield return BuildRoom();

            Assert.AreEqual("wall_n", views.CurrentId);
            Assert.IsFalse(views.IsTransitioning);
        }

        [UnityTest]
        public IEnumerator TurnRight_FromNorth_GoesEast_AndWraps()
        {
            yield return BuildRoom();

            views.TurnRight();
            Assert.AreEqual("wall_e", views.CurrentId);
            views.TurnRight();
            views.TurnRight();
            views.TurnRight();
            Assert.AreEqual("wall_n", views.CurrentId);
        }

        [UnityTest]
        public IEnumerator GoTo_DuringTransition_Ignored()
        {
            yield return BuildRoom();

            views.GoTo("zoom_clock");
            Assert.IsTrue(views.IsTransitioning);
            views.GoTo("wall_e");
            yield return new WaitForSeconds(0.6f);

            Assert.AreEqual("zoom_clock", views.CurrentId);
            Assert.IsFalse(views.IsTransitioning);
            Assert.That(Vector3.Distance(views.cam.transform.position, new Vector3(0, 1, 2)), Is.LessThan(0.001f));
        }

        [UnityTest]
        public IEnumerator Back_FromZoom_ReturnsToParentWall()
        {
            yield return BuildRoom();
            views.GoTo("zoom_clock");
            yield return new WaitForSeconds(0.6f);

            views.Back();
            yield return new WaitForSeconds(0.6f);

            Assert.AreEqual("wall_n", views.CurrentId);
        }

        [UnityTest]
        public IEnumerator TurnInZoom_Ignored()
        {
            yield return BuildRoom();
            views.GoTo("zoom_clock");
            yield return new WaitForSeconds(0.6f);

            views.TurnRight();

            Assert.AreEqual("zoom_clock", views.CurrentId);
        }

        [UnityTest]
        public IEnumerator Click_DuringTransition_Ignored()
        {
            yield return BuildRoom();
            var pickup = Spawn<Pickup>("Key");
            pickup.item = Item("small_key");
            yield return null;

            views.GoTo("zoom_clock");

            Assert.IsFalse(input.ClickFor(pickup));
            Assert.IsFalse(Session.State.Inventory.Contains("small_key"));
        }

        [UnityTest]
        public IEnumerator Click_WhilePointerBlocked_Ignored()
        {
            yield return BuildRoom();
            var pickup = Spawn<Pickup>("Key");
            pickup.item = Item("small_key");
            yield return null;
            InteractionController.PointerBlocked = () => true;
            try
            {
                Assert.IsFalse(input.ClickFor(pickup));
            }
            finally
            {
                InteractionController.PointerBlocked = () => false;
            }
        }

        [UnityTest]
        public IEnumerator DoubleClick_PickupAddedOnce()
        {
            yield return BuildRoom();
            var pickup = Spawn<Pickup>("Key");
            pickup.item = Item("small_key");
            yield return null;

            Assert.IsTrue(input.ClickFor(pickup));
            Assert.IsFalse(input.ClickFor(pickup));

            Assert.AreEqual(1, Session.State.Inventory.Items.Count);
        }

        [UnityTest]
        public IEnumerator Click_ZoomRegion_MovesToItsView_ThenIsSkipped()
        {
            yield return BuildRoom();
            var clock = Spawn<Examinable>("ClockRegion");
            clock.zoomView = "zoom_clock";
            clock.description = Text("obj.clock");
            yield return null;

            Assert.IsTrue(input.ClickFor(clock));
            Assert.AreEqual("zoom_clock", views.CurrentId);
            Assert.AreEqual("obj.clock", LastMessage);
            yield return new WaitForSeconds(0.6f);

            Assert.IsFalse(input.CanClick(clock));
        }

        [UnityTest]
        public IEnumerator Raycast_SceneryInFront_BlocksObjectBehind()
        {
            yield return BuildRoom();
            views.cam.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
            var wall = GameObject.CreatePrimitive(PrimitiveType.Cube);
            wall.transform.position = new Vector3(0, 0, 2);
            var pickup = Spawn<Pickup>("Key");
            pickup.item = Item("small_key");
            pickup.gameObject.AddComponent<BoxCollider>();
            pickup.transform.position = new Vector3(0, 0, 4);
            yield return new WaitForFixedUpdate();

            var center = new Vector2(views.cam.pixelWidth / 2f, views.cam.pixelHeight / 2f);
            Assert.IsNull(input.TargetAt(center));

            Object.DestroyImmediate(wall);
            yield return new WaitForFixedUpdate();
            Assert.AreSame(pickup, input.TargetAt(center));
        }
    }

    /// <summary>View tests that need the real room scene rather than a hand-built one.</summary>
    public class ViewTestsInRoom : RoomSceneFixture
    {
        /// <summary>
        /// The puzzle flags in play order (PlaythroughTests.Solution). The room is checked in the opening state and after
        /// each flag is added on top of the earlier ones, so every state a player sees is covered: an opened drawer or
        /// safe door can block an item that was fine while it was closed. The door (door_open) is left out: opening it
        /// ends the game.
        /// </summary>
        static readonly string[] PlayOrder = { "p1_books", "p2_drawer", "p3_painting", "p4_clock", "p5_musicbox", "p6_safe" };

        [UnityTest]
        public IEnumerator EveryInteractable_IsHittableFromItsView()
        {
            yield return null;
            var input = Object.FindFirstObjectByType<InteractionController>();
            var views = Object.FindObjectsByType<ViewPoint>(FindObjectsSortMode.None).OrderBy(v => v.id).ToArray();
            Assert.Greater(views.Length, 4, "the room has wall and zoom views");

            var failures = new List<string>();
            var flagsSet = new List<string>();
            var checkedAtAll = new HashSet<Interactable>();
            for (int step = 0; step <= PlayOrder.Length; step++)
            {
                if (step > 0)
                {
                    flagsSet.Add(PlayOrder[step - 1]);
                    Session.State.SetFlag(PlayOrder[step - 1]);
                    yield return new WaitForSeconds(Object.FindObjectsByType<FlagMotion>(FindObjectsSortMode.None).Max(m => m.duration) + 0.2f);
                }
                string state = flagsSet.Count == 0 ? "opening state" : "flags " + string.Join("+", flagsSet);
                var active = Object.FindObjectsByType<Interactable>(FindObjectsSortMode.None).Where(i => i.IsInteractive).ToArray();
                if (step == 0)
                    Assert.Greater(active.Length, 20, "the room has its interactables");
                var opened = Object.FindObjectsByType<FlagMotion>(FindObjectsSortMode.None)
                    .Where(m => Session.State.HasFlag(m.flag)).Select(m => m.target).ToArray();
                foreach (var target in active)
                {
                    checkedAtAll.Add(target);
                    // Controls mounted on a part that swung open (the safe's dials and handle on its door) belong to the
                    // puzzle that opened it; they are clicked before that flag, which the earlier states cover. Items
                    // (pickups) in the container are not exempt.
                    if (!(target is Pickup) && opened.Any(part => target.transform.IsChildOf(part)))
                        continue;
                    // An item inside a container is clicked from that container's close-up; anything else from any view.
                    var close = CloseUpOf(target);
                    var tried = close != null ? views.Where(v => v.id == close).ToArray() : views;
                    if (TryViews(input, tried, target) == null)
                        failures.Add($"  [{state}] {PathOf(target.transform)} (colliders={target.GetComponentsInChildren<Collider>().Count(c => c.enabled)}); "
                            + $"tried {(close != null ? "its close-up " : "")}{string.Join(", ", tried.Select(v => v.id))}");
                }
            }

            Assert.IsEmpty(failures, "interactables that cannot be clicked where the player expects to:\n" + string.Join("\n", failures));
            Assert.AreEqual(Object.FindObjectsByType<Interactable>(FindObjectsInactive.Include, FindObjectsSortMode.None).Length,
                checkedAtAll.Count, "every interactable was active, and so checked, in some state");
        }

        /// <summary>
        /// The zoom view of the prop an interactable sits inside (the ZoomRegion the room builder puts on each container
        /// prop: shelf, workbench, wall clock, painting, safe), or null when it belongs to no container.
        /// </summary>
        static string CloseUpOf(Interactable target)
        {
            for (var t = target.transform.parent; t != null; t = t.parent)
                foreach (Transform child in t)
                    if (child.TryGetComponent(out Interactable region) && region != target && !string.IsNullOrEmpty(region.zoomView))
                        return region.zoomView;
            return null;
        }

        /// <summary>The first view whose camera lands a click on <paramref name="target"/> at one of its colliders' sample points.</summary>
        string TryViews(InteractionController input, IEnumerable<ViewPoint> views, Interactable target)
        {
            var cam = Views.cam;
            var pose = (cam.transform.position, cam.transform.rotation, cam.fieldOfView);
            try
            {
                Physics.SyncTransforms();
                foreach (var view in views)
                {
                    if (target.zoomView == view.id)
                        continue;
                    cam.transform.SetPositionAndRotation(view.transform.position, view.transform.rotation);
                    cam.fieldOfView = view.fov;
                    foreach (var collider in target.GetComponentsInChildren<Collider>().Where(c => c.enabled))
                    foreach (var world in ClickSampling.SamplePoints(collider))
                    {
                        var screen = cam.WorldToScreenPoint(world);
                        if (screen.z <= 0 || screen.x < 0 || screen.y < 0 || screen.x > Screen.width || screen.y > Screen.height)
                            continue;
                        if (input.TargetAt(screen, view.id) == target)
                            return view.id;
                    }
                }
                return null;
            }
            finally
            {
                cam.transform.SetPositionAndRotation(pose.position, pose.rotation);
                cam.fieldOfView = pose.fieldOfView;
            }
        }

        /// <summary>
        /// The clock close-up shows the whole dial (the 7:40 clue and both hands), the whole case from cornice to base, and,
        /// once the clock opens, the crank on its post, on the narrowest (16:10) and the widest (21:9) supported screens.
        /// </summary>
        [UnityTest]
        public IEnumerator ClockCloseUp_FramesTheDialAndTheCrank()
        {
            yield return null;
            Session.State.SetFlag("p4_clock");
            yield return new WaitForSeconds(Object.FindObjectsByType<FlagMotion>(FindObjectsSortMode.None).Max(m => m.duration) + 0.2f);

            var clock = Object.FindFirstObjectByType<DialPuzzle>();
            var dial = clock.GetComponentsInChildren<Renderer>().Single(r => r.name == "dial").bounds;
            var clockCase = clock.GetComponentsInChildren<Renderer>().Single(r => r.name == "case").bounds;
            var crank = Object.FindObjectsByType<Pickup>(FindObjectsSortMode.None).Single(p => p.item.id == "crank");
            Assert.IsTrue(crank.gameObject.activeInHierarchy, "the crank shows once the clock opens");
            var crankBounds = crank.GetComponentsInChildren<Renderer>().Select(r => r.bounds)
                .Aggregate((a, b) => { a.Encapsulate(b); return a; });

            var outside = OutsideView("zoom_clock", new[] { ("dial", dial), ("case", clockCase), ("crank", crankBounds) });
            Assert.IsEmpty(outside, "the clock close-up cuts off:\n" + string.Join("\n", outside));
        }

        /// <summary>
        /// The shelf close-up shows the four clue books, the gear jar on its shelf (clicked from here: it sits inside the
        /// shelf's zoom region) and, once the books are solved, the small key in the opened compartment, on the narrowest
        /// (16:10) and the widest (21:9) supported screens.
        /// </summary>
        [UnityTest]
        public IEnumerator ShelfCloseUp_FramesTheBooksTheJarAndTheKey()
        {
            yield return null;
            Session.State.SetFlag("p1_books");
            yield return new WaitForSeconds(Object.FindObjectsByType<FlagMotion>(FindObjectsSortMode.None).Max(m => m.duration) + 0.2f);

            var targets = Object.FindFirstObjectByType<SequencePuzzle>().GetComponentsInChildren<SequenceButton>()
                .Select(b => (b.id, RendererBounds(b.gameObject))).ToList();
            Assert.AreEqual(4, targets.Count, "the shelf has its four clue books");
            var jar = Object.FindObjectsByType<Examinable>(FindObjectsSortMode.None).Single(e => e.name == "gear_jar");
            targets.Add(("gear_jar", RendererBounds(jar.gameObject)));
            var key = Object.FindObjectsByType<Pickup>(FindObjectsSortMode.None).Single(p => p.item.id == "small_key");
            Assert.IsTrue(key.gameObject.activeInHierarchy, "the small key shows once the books are solved");
            targets.Add(("small_key", RendererBounds(key.gameObject)));

            var outside = OutsideView("zoom_shelf", targets);
            Assert.IsEmpty(outside, "the shelf close-up cuts off:\n" + string.Join("\n", outside));
        }

        static Bounds RendererBounds(GameObject go) =>
            go.GetComponentsInChildren<Renderer>().Select(r => r.bounds).Aggregate((a, b) => { a.Encapsulate(b); return a; });

        /// <summary>Every bounds corner that view <paramref name="viewId"/> leaves outside its frame (1% margin) at the
        /// 16:10 and 21:9 aspects.</summary>
        List<string> OutsideView(string viewId, IEnumerable<(string Name, Bounds Bounds)> targets)
        {
            var view = Object.FindObjectsByType<ViewPoint>(FindObjectsSortMode.None).Single(v => v.id == viewId);
            var cam = Views.cam;
            cam.transform.SetPositionAndRotation(view.transform.position, view.transform.rotation);
            cam.fieldOfView = view.fov;
            var outside = new List<string>();
            try
            {
                foreach (float aspect in new[] { 16f / 10f, 21f / 9f })
                {
                    cam.aspect = aspect;
                    foreach (var (name, bounds) in targets)
                    foreach (var corner in Corners(bounds))
                    {
                        var p = cam.WorldToViewportPoint(corner);
                        if (p.x < 0.01f || p.x > 0.99f || p.y < 0.01f || p.y > 0.99f)
                            outside.Add($"{name} corner {corner} at viewport {(Vector2)p} (aspect {aspect:0.00})");
                    }
                }
            }
            finally
            {
                cam.ResetAspect();
            }
            return outside;
        }

        static IEnumerable<Vector3> Corners(Bounds b)
        {
            for (int i = 0; i < 8; i++)
                yield return b.center + Vector3.Scale(b.extents, new Vector3(i & 1, (i >> 1) & 1, (i >> 2) & 1) * 2 - Vector3.one);
        }

        static string PathOf(Transform t) => t.parent == null ? t.name : PathOf(t.parent) + "/" + t.name;
    }
}
