using UnityEngine;
using UnityEngine.Localization;
using Workshop.Core;

namespace Workshop.Interaction
{
    /// <summary>Anything the player can click in the room.</summary>
    public abstract class Interactable : MonoBehaviour
    {
        public LocalizedString description = new();
        /// <summary>View to move to when clicked from further away; empty for none.</summary>
        public string zoomView;

        public virtual bool IsInteractive => isActiveAndEnabled;

        protected static GameSession Session => GameSession.Current;
        protected static GameState State => GameSession.Current.State;

        public abstract void Click();

        protected static void Say(LocalizedString text) => Session.Say(text);
    }
}
