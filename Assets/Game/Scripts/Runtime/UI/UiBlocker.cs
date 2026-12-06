using System;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UIElements;

namespace Workshop.UI
{
    /// <summary>Keeps clicks on the HUD, or behind an open card, from reaching the room.</summary>
    public sealed class UiBlocker
    {
        readonly IPanel panel;
        readonly Func<bool> modalOpen;

        public UiBlocker(IPanel panel, Func<bool> modalOpen)
        {
            this.panel = panel;
            this.modalOpen = modalOpen;
        }

        public bool IsBlocked() =>
            modalOpen() || (Mouse.current != null && IsOverUi(Mouse.current.position.ReadValue()));

        public bool IsOverUi(Vector2 screenPosition)
        {
            var flipped = new Vector2(screenPosition.x, Screen.height - screenPosition.y);
            return panel.Pick(RuntimePanelUtils.ScreenToPanel(panel, flipped)) != null;
        }
    }
}
