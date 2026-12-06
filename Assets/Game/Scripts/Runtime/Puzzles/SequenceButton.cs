using UnityEngine;
using Workshop.Interaction;

namespace Workshop.Puzzles
{
    public sealed class SequenceButton : Interactable
    {
        public string id;
        public SequencePuzzle owner;
        /// <summary>Local offset applied while pressed in.</summary>
        public Vector3 pressedOffset = new(0f, 0f, 0.03f);

        Vector3 restPosition;

        public bool IsPressed { get; private set; }

        void Awake() => restPosition = transform.localPosition;

        void Start() => owner.Register(this);

        public void SetPressed(bool pressed)
        {
            IsPressed = pressed;
            transform.localPosition = pressed ? restPosition + pressedOffset : restPosition;
        }

        public override void Click() => owner.Press(this);
    }
}
