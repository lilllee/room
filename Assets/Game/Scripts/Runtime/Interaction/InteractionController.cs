using System;
using UnityEngine;
using UnityEngine.InputSystem;
using Workshop.Audio;
using Workshop.View;

namespace Workshop.Interaction
{
    /// <summary>Turns mouse input into clicks on interactables in the room. Right click steps back out of a close-up.</summary>
    public sealed class InteractionController : MonoBehaviour
    {
        /// <summary>True while the pointer is over UI or a menu is open; set by the UI layer.</summary>
        public static Func<bool> PointerBlocked = () => false;

        public ViewController views;
        public LayerMask mask = ~0;
        public Texture2D hoverCursor;
        public Vector2 hoverHotspot;

        readonly RaycastHit[] hits = new RaycastHit[16];
        Interactable hovered;

        public bool CanClick(Interactable target) =>
            target != null
            && target.IsInteractive
            && !views.IsTransitioning
            && !PointerBlocked()
            && target.zoomView != views.CurrentId;

        public bool ClickFor(Interactable target)
        {
            if (!CanClick(target))
                return false;
            bool zooms = !string.IsNullOrEmpty(target.zoomView);
            if (!zooms && RefusesSelectedItem(target))
                return true;
            target.Click();
            if (zooms)
                views.GoTo(target.zoomView);
            return true;
        }

        /// <summary>
        /// Using the held item on something that does not take items: "can't use that here", and the item goes back
        /// to the bar. Only an <see cref="ItemUseTarget"/> judges items itself; a close-up region keeps the item held
        /// so it can be used inside.
        /// </summary>
        static bool RefusesSelectedItem(Interactable target)
        {
            var session = GameSession.Current;
            var inventory = session != null ? session.State.Inventory : null;
            if (inventory?.Selected == null || target is ItemUseTarget)
                return false;
            inventory.Select(null);
            AudioService.Play(Sfx.Wrong);
            session.Say(Texts.Get("msg.wrong_item"));
            return true;
        }

        void Update()
        {
            var mouse = Mouse.current;
            if (mouse == null || views.cam == null)
                return;

            SetHovered(PointerBlocked() || views.IsTransitioning ? null : TargetAt(mouse.position.ReadValue()));

            if (mouse.leftButton.wasPressedThisFrame && hovered != null)
                ClickFor(hovered);
            else if (mouse.rightButton.wasPressedThisFrame && !PointerBlocked())
                views.Back();
        }

        public Interactable TargetAt(Vector2 screenPoint)
        {
            var target = TargetAt(screenPoint, views.CurrentId);
            return target != null && CanClick(target) ? target : null;
        }

        /// <summary>
        /// What a click at <paramref name="screenPoint"/> would land on if the camera were in view
        /// <paramref name="viewId"/>: that view's own close-up region is transparent, other scenery is not.
        /// </summary>
        public Interactable TargetAt(Vector2 screenPoint, string viewId)
        {
            var ray = views.cam.ScreenPointToRay(screenPoint);
            int count = Physics.RaycastNonAlloc(ray, hits, 50f, mask, QueryTriggerInteraction.Collide);
            Array.Sort(hits, 0, count, HitDistance.Instance);
            for (int i = 0; i < count; i++)
            {
                var target = hits[i].collider.GetComponentInParent<Interactable>();
                if (target == null)
                    return null; // scenery in front blocks everything behind it
                if (target.zoomView == viewId)
                    continue; // the close-up region we are already inside
                return target.IsInteractive ? target : null;
            }
            return null;
        }

        void SetHovered(Interactable target)
        {
            if (target == hovered)
                return;
            if (hovered != null && hovered.TryGetComponent(out Highlight old))
                old.Set(false);
            hovered = target;
            if (hovered != null && hovered.TryGetComponent(out Highlight now))
                now.Set(true);
            Cursor.SetCursor(hovered != null ? hoverCursor : null, hoverHotspot, CursorMode.Auto);
        }

        void OnDisable() => SetHovered(null);

        sealed class HitDistance : System.Collections.Generic.IComparer<RaycastHit>
        {
            public static readonly HitDistance Instance = new();
            public int Compare(RaycastHit a, RaycastHit b) => a.distance.CompareTo(b.distance);
        }
    }
}
