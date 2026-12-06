using System.Linq;
using UnityEngine.UIElements;
using Workshop.Content;
using Workshop.Core;

namespace Workshop.UI
{
    /// <summary>Hints for the first unsolved puzzle, revealed one at a time on request.</summary>
    public sealed class HintPanelView
    {
        readonly Modal modal;
        readonly VisualElement lines;
        readonly Label intro;
        readonly Button more;
        readonly GameState state;
        readonly RoomDef room;

        public HintPanelView(VisualElement root, GameState state, RoomDef room)
        {
            this.state = state;
            this.room = room;
            modal = new Modal(root.Q("hint-panel"));
            lines = root.Q("hint-lines");
            intro = root.Q<Label>("hint-intro");
            more = root.Q<Button>("hint-more");
            more.clicked += RevealNext;
            root.Q<Button>("hint-close").clicked += modal.Close;
        }

        public bool IsOpen => modal.IsOpen;

        public void Open()
        {
            Refresh();
            modal.Open();
        }

        public void Close() => modal.Close();

        void RevealNext()
        {
            string current = HintProgress.Current(room.Steps, state);
            if (current == null)
                return;
            state.RevealHint(current);
            Refresh();
        }

        public void Refresh()
        {
            string current = HintProgress.Current(room.Steps, state);
            lines.Clear();
            Localized.Bind(intro, current == null ? "ui.hint_none" : "ui.hint_intro");
            if (current == null)
            {
                more.SetEnabled(false);
                return;
            }

            var puzzle = room.puzzles.First(p => p.id == current);
            int level = state.HintLevel(current);
            for (int i = 0; i < level; i++)
            {
                var line = new Label();
                line.AddToClassList("hint-line");
                Localized.Bind(line, puzzle.hints[i]);
                lines.Add(line);
            }
            more.SetEnabled(level < GameState.MaxHintLevel);
        }
    }
}
