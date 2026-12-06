using System.Collections;
using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;
using Workshop.Interaction;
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
        /// Flags that open the room's containers (drawer, painting, clock case, music box, safe). Interactables that sit
        /// inside one are only reachable once it is open, so any that cannot be hit in the opening state are tried
        /// again with these set. The door is left out: opening it ends the game.
        /// </summary>
        static readonly string[] ContainerFlags = { "p1_books", "p2_drawer", "p3_painting", "p4_clock", "p5_musicbox", "p6_safe" };

        [UnityTest]
        public IEnumerator EveryInteractable_IsHittableFromItsView()
        {
            yield return null;
            var input = Object.FindFirstObjectByType<InteractionController>();
            var views = Object.FindObjectsByType<ViewPoint>(FindObjectsSortMode.None).OrderBy(v => v.id).ToArray();
            Assert.Greater(views.Length, 4, "the room has wall and zoom views");

            var all = Object.FindObjectsByType<Interactable>(FindObjectsSortMode.None);
            Assert.Greater(all.Length, 20, "the room has its interactables");

            // State 1: the room as it opens. Whatever is hittable here is done.
            var pending = all.Where(i => TryViews(input, views, i) == null).ToList();

            // State 2: containers open, for what sits inside them or only appears once something is solved.
            // Anything that was hidden at the start (inactive) is found now and must be hittable too.
            foreach (var flag in ContainerFlags)
                Session.State.SetFlag(flag);
            yield return new WaitForSeconds(Object.FindObjectsByType<FlagMotion>(FindObjectsSortMode.None).Max(m => m.duration) + 0.2f);
            var done = new HashSet<Interactable>(all.Except(pending));
            pending = Object.FindObjectsByType<Interactable>(FindObjectsInactive.Include, FindObjectsSortMode.None)
                .Where(i => !done.Contains(i) && TryViews(input, views, i) == null).ToList();

            Assert.IsEmpty(pending, "interactables no view can click, in the opening state or with every container open:\n"
                + string.Join("\n", pending.Select(i => $"  {PathOf(i.transform)} (active={i.isActiveAndEnabled}, colliders={i.GetComponentsInChildren<Collider>().Count(c => c.enabled)}); tried {string.Join(", ", views.Select(v => v.id))}")));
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

        static string PathOf(Transform t) => t.parent == null ? t.name : PathOf(t.parent) + "/" + t.name;
    }
}
