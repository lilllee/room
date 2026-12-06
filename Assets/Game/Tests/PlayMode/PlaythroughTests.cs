using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;
using Workshop.Interaction;
using Workshop.Puzzles;
using Workshop.View;
using Object = UnityEngine.Object;

namespace Workshop.Tests
{
    /// <summary>
    /// Plays room 1 the way a player does: every action walks to a view where the target is on screen,
    /// then clicks the pixel under it. A target that cannot be seen and hit from any view fails the run.
    /// </summary>
    public class PlaythroughTests : RoomSceneFixture
    {
        static readonly int[] SafeCode = Symbols.SafeCode;

        InteractionController Input => Object.FindFirstObjectByType<InteractionController>();

        // ---------- the solution, puzzle by puzzle ----------

        /// <summary>Each group ends with a puzzle solved; the resume test reloads between groups.</summary>
        IEnumerable<Func<IEnumerator>[]> Solution(bool withMistakes)
        {
            yield return new Func<IEnumerator>[]
            {
                () => Take("note1"),
                withMistakes ? () => Click(Book("book_moon")) : null,          // wrong first book resets
                () => Click(Book("book_sun")),
                withMistakes ? () => Click(Book("book_tree")) : null,          // wrong second book
                () => Click(Book("book_sun")),
                () => Click(Book("book_wave")),
                () => Click(Book("book_tree")),
                () => Click(Book("book_moon")),
                () => Expect("p1_books"),
                () => Take("small_key"),
            };
            yield return new Func<IEnumerator>[]
            {
                withMistakes ? () => Use("note1", LockFor("small_key")) : null,   // wrong item on the drawer
                () => Use("small_key", LockFor("small_key")),
                () => Expect("p2_drawer"),
                () => Take("magnifier"),
                () => Take("note2"),
            };
            yield return new Func<IEnumerator>[]
            {
                withMistakes ? () => Use("note2", LockFor("magnifier")) : null,
                () => Use("magnifier", LockFor("magnifier")),
                () => Expect("p3_painting"),
            };
            yield return new Func<IEnumerator>[]
            {
                withMistakes ? () => Repeat(12, () => Click(Hand(hour: false))) : null,   // a full turn changes nothing
                () => Repeat(3, () => Click(Hand(hour: true))),
                () => Repeat(7, () => Click(Hand(hour: false))),
                () => Expect("p4_clock"),
                () => Take("crank"),
            };
            yield return new Func<IEnumerator>[]
            {
                withMistakes ? () => Click(LockFor("crank")) : null,             // nothing selected
                () => Use("crank", LockFor("crank")),
                () => Expect("p5_musicbox"),
                () => Take("note3"),
            };
            yield return new Func<IEnumerator>[]
            {
                withMistakes ? () => Click(Only<CodeHandle>()) : null,          // wrong code
                () => SetCode(),
                () => Click(Only<CodeHandle>()),
                () => Expect("p6_safe"),
                () => Take("door_key"),
                () => Take("note4"),
            };
            yield return new Func<IEnumerator>[]
            {
                withMistakes ? () => Click(LockFor("door_key")) : null,
                () => Use("door_key", LockFor("door_key")),
                () => Expect("door_open"),
            };
        }

        // ---------- tests ----------

        [UnityTest]
        public IEnumerator FullPlaythrough_ReachesEnding()
        {
            yield return PlayAll(withMistakes: false, resumeAfterEachPuzzle: false);
        }

        [UnityTest]
        public IEnumerator Playthrough_WithWrongAttemptsEverywhere_StillCompletes()
        {
            yield return PlayAll(withMistakes: true, resumeAfterEachPuzzle: false);
        }

        [UnityTest]
        public IEnumerator Playthrough_QuitAndContinue_AfterEachPuzzle()
        {
            yield return PlayAll(withMistakes: false, resumeAfterEachPuzzle: true);
        }

        [UnityTest]
        public IEnumerator NoInteractableHasEmptyDescription()
        {
            yield return null;
            var all = Object.FindObjectsByType<Interactable>(FindObjectsInactive.Include, FindObjectsSortMode.None);
            Assert.Greater(all.Length, 20);
            foreach (var interactable in all)
            {
                Assert.IsFalse(interactable.description == null || interactable.description.IsEmpty,
                    $"{Path(interactable.transform)} has no description");
                string text = interactable.description.GetLocalizedString();
                Assert.IsFalse(string.IsNullOrWhiteSpace(text) || text.StartsWith("No translation"),
                    $"{Path(interactable.transform)}: '{text}'");
            }
        }

        // ---------- driver ----------

        IEnumerator PlayAll(bool withMistakes, bool resumeAfterEachPuzzle)
        {
            bool escaped = false;
            Session.Escaped += () => escaped = true;

            foreach (var group in Solution(withMistakes))
            {
                foreach (var step in group.Where(s => s != null))
                    yield return step();

                if (resumeAfterEachPuzzle && !escaped)
                {
                    yield return LoadRoomScene(continueSave: true);
                    Session.Escaped += () => escaped = true;
                }
            }

            yield return null;
            Assert.IsTrue(escaped, "Escaped was raised");
            Assert.IsFalse(File.Exists(SavePath), "the save is deleted on escape");
        }

        IEnumerator Take(string item)
        {
            var pickup = Find<Pickup>(p => p.item.id == item);
            Assert.IsTrue(pickup.gameObject.activeInHierarchy, $"{item} is visible to pick up");
            yield return Click(pickup);
            Assert.IsTrue(Session.State.Inventory.Contains(item), $"picked up {item}");
        }

        IEnumerator Use(string item, Interactable target)
        {
            Assert.IsTrue(Session.State.Inventory.Contains(item), $"holding {item}");
            yield return Reach(target);
            Session.State.Inventory.Select(item);
            yield return ClickVisible(target);
        }

        IEnumerator Expect(string flag)
        {
            yield return WaitIdle();
            Assert.IsTrue(Session.State.HasFlag(flag), $"{flag} is set");
            // Let doors, drawers and panels finish opening, as a player watching them would.
            float longest = Object.FindObjectsByType<FlagMotion>(FindObjectsSortMode.None).Max(m => m.duration);
            yield return new WaitForSeconds(longest + 0.1f);
        }

        static IEnumerator Repeat(int times, Func<IEnumerator> step)
        {
            for (int i = 0; i < times; i++)
                yield return step();
        }

        IEnumerator SetCode()
        {
            var codeLock = Only<CodeLockPuzzle>();
            for (int dial = 0; dial < SafeCode.Length; dial++)
            {
                int guard = 0;
                while (codeLock.Current[dial] != SafeCode[dial])
                {
                    Assert.Less(guard++, 4, $"dial {dial} cycles through four symbols");
                    yield return Click(codeLock.dials[dial]);
                }
            }
        }

        /// <summary>Walks to a view showing <paramref name="target"/> and clicks it there.</summary>
        IEnumerator Click(Interactable target)
        {
            yield return Reach(target);
            yield return ClickVisible(target);
        }

        IEnumerator ClickVisible(Interactable target)
        {
            yield return WaitIdle();
            var point = HitPoint(target);
            Assert.IsTrue(point.HasValue, $"{Path(target.transform)} can be clicked from {Views.CurrentId}");
            Assert.IsTrue(Input.ClickFor(Input.TargetAt(point.Value)), $"click on {Path(target.transform)} accepted");
            yield return WaitIdle();
        }

        IEnumerator Reach(Interactable target)
        {
            yield return WaitIdle();
            if (HitPoint(target).HasValue)
                yield break;

            var view = BestViewFor(target);
            Assert.IsNotNull(view, $"no view can see {Path(target.transform)}\n{Diagnose(target)}");
            yield return GoTo(view);
        }

        /// <summary>Navigates the way a player can: back out to a wall, turn, then click into a zoom view.</summary>
        IEnumerator GoTo(ViewPoint view)
        {
            var wall = view.IsWall ? view : AllViews().First(v => v.id == view.parentId);
            while (!Views.Current.IsWall)
            {
                Views.Back();
                yield return WaitIdle();
            }
            for (int turns = 0; Views.CurrentId != wall.id; turns++)
            {
                Assert.Less(turns, 4, $"wall {wall.id} is reachable by turning");
                Views.TurnRight();
                yield return WaitIdle();
            }
            if (view.IsWall)
                yield break;

            var region = Object.FindObjectsByType<Interactable>(FindObjectsSortMode.None).First(i => i.zoomView == view.id);
            yield return ClickVisible(region);
            Assert.AreEqual(view.id, Views.CurrentId, $"clicking {region.name} zooms to {view.id}");
        }

        /// <summary>The closest view (zoom views first) from which a click lands on the target.</summary>
        ViewPoint BestViewFor(Interactable target)
        {
            var cam = Views.cam.transform;
            var pose = (cam.position, cam.rotation, Views.cam.fieldOfView);
            try
            {
                return AllViews()
                    .OrderBy(v => v.IsWall)
                    .ThenBy(v => Vector3.Distance(v.transform.position, target.transform.position))
                    .FirstOrDefault(v =>
                    {
                        cam.SetPositionAndRotation(v.transform.position, v.transform.rotation);
                        Views.cam.fieldOfView = v.fov;
                        return HitPoint(target, v.id).HasValue;
                    });
            }
            finally
            {
                cam.SetPositionAndRotation(pose.position, pose.rotation);
                Views.cam.fieldOfView = pose.fieldOfView;
            }
        }

        /// <summary>A screen point that the room's raycast resolves to <paramref name="target"/>, if any.</summary>
        Vector2? HitPoint(Interactable target, string viewId = null)
        {
            viewId ??= Views.CurrentId;
            if (target.zoomView == viewId)
                return null;
            // A player's next click comes at least one physics step after the last one moved something (a clock hand
            // turning); the test clicks within the same frames, so bring the colliders up to date first.
            Physics.SyncTransforms();
            var colliders = target.GetComponentsInChildren<Collider>().Where(c => c.enabled).ToArray();
            foreach (var collider in colliders)
            {
                foreach (var world in SamplePoints(collider))
                {
                    var screen = Views.cam.WorldToScreenPoint(world);
                    if (screen.z <= 0 || screen.x < 0 || screen.y < 0 || screen.x > Screen.width || screen.y > Screen.height)
                        continue;
                    if (Input.TargetAt(screen, viewId) == target)
                        return screen;
                }
            }
            return null;
        }

        /// <summary>For a failure message: what the ray toward the target's centre hits first, from every view.</summary>
        string Diagnose(Interactable target)
        {
            var cam = Views.cam.transform;
            var pose = (cam.position, cam.rotation, Views.cam.fieldOfView);
            var lines = new List<string>();
            var center = target.GetComponentsInChildren<Collider>().Select(c => c.bounds.center).DefaultIfEmpty(target.transform.position).First();
            foreach (var v in AllViews().OrderBy(v => v.id))
            {
                cam.SetPositionAndRotation(v.transform.position, v.transform.rotation);
                Views.cam.fieldOfView = v.fov;
                var screen = Views.cam.WorldToScreenPoint(center);
                var ray = Views.cam.ScreenPointToRay(screen);
                var hits = Physics.RaycastAll(ray, 50f).OrderBy(h => h.distance).Take(3)
                    .Select(h => $"{Path(h.collider.transform)}@{h.distance:F2}");
                lines.Add($"  {v.id}: screen {screen.x:F0},{screen.y:F0} of {Screen.width}x{Screen.height} -> {string.Join(" | ", hits)}");
            }
            cam.SetPositionAndRotation(pose.position, pose.rotation);
            Views.cam.fieldOfView = pose.fieldOfView;
            return string.Join("\n", lines);
        }

        /// <summary>
        /// Points spread over the collider itself, the way a player aims at whatever part is visible: a box is sampled
        /// along its own axes, so a thin rotated part (a clock hand partly under the other hand) still gets its tip tried.
        /// </summary>
        static IEnumerable<Vector3> SamplePoints(Collider collider)
        {
            if (collider is BoxCollider box)
            {
                foreach (var offset in SamplePattern)
                    yield return box.transform.TransformPoint(box.center + Vector3.Scale(box.size * 0.45f, offset));
                yield break;
            }
            var b = collider.bounds;
            foreach (var offset in SamplePattern)
                yield return b.center + Vector3.Scale(b.extents * 0.7f, offset);
        }

        static readonly Vector3[] SamplePattern =
        {
            Vector3.zero,
            new(-1, 0, 0), new(1, 0, 0), new(0, -1, 0), new(0, 1, 0),
            new(0, 0, -1), new(0, 0, 1), new(-1, -1, -1), new(1, 1, -1),
        };

        IEnumerator WaitIdle()
        {
            yield return null;
            float deadline = Time.realtimeSinceStartup + 5f;
            while (Views.IsTransitioning)
            {
                Assert.Less(Time.realtimeSinceStartup, deadline, "view transition finishes");
                yield return null;
            }
        }

        static IEnumerable<ViewPoint> AllViews() => Object.FindObjectsByType<ViewPoint>(FindObjectsSortMode.None);

        static T Find<T>(Func<T, bool> match) where T : Object
        {
            var found = Object.FindObjectsByType<T>(FindObjectsInactive.Include, FindObjectsSortMode.None).FirstOrDefault(match);
            Assert.IsNotNull(found, $"a {typeof(T).Name} matching the step exists");
            return found;
        }

        static T Only<T>() where T : Object => Find<T>(_ => true);
        static SequenceButton Book(string id) => Find<SequenceButton>(b => b.id == id);
        static DialHand Hand(bool hour) => Find<DialHand>(h => h.isHourHand == hour);
        static ItemUseTarget LockFor(string item) => Find<ItemUseTarget>(t => t.requiredItem == item);

        static string Path(Transform t) => t.parent == null ? t.name : Path(t.parent) + "/" + t.name;
    }
}
