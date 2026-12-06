using System.Collections;
using UnityEngine;
using UnityEngine.UIElements;

namespace Workshop.UI
{
    /// <summary>
    /// After the escape: the door opens, the screen washes to morning white, two lines fade in,
    /// then the hint count. A click returns to the title.
    /// </summary>
    [RequireComponent(typeof(HudView))]
    public sealed class EndingView : MonoBehaviour
    {
        public VisualTreeAsset tree;
        public float doorSeconds = 1f;
        public float whiteSeconds = 2f;
        public float lineSeconds = 1.5f;

        HudView hud;
        VisualElement ending;
        GameSession session;
        bool finished;

        public bool IsOpen { get; private set; }

        void Start()
        {
            hud = GetComponent<HudView>();
            session = GameSession.Current;
            ending = Overlay.Add(hud.Overlays, tree).Q("ending");
            ending.RegisterCallback<ClickEvent>(_ =>
            {
                if (finished)
                    StartCoroutine(SceneFlow.ToTitle(hud.Fader));
            });
            hud.RegisterOverlay(() => IsOpen);
            session.Escaped += OnEscaped;
        }

        void OnDestroy()
        {
            if (session != null)
                session.Escaped -= OnEscaped;
        }

        void OnEscaped() => StartCoroutine(Play());

        IEnumerator Play()
        {
            yield return new WaitForSeconds(doorSeconds);
            IsOpen = true;
            hud.CloseAll();
            Localized.Bind(ending.Q<Label>("ending-1"), "ending.1");
            Localized.Bind(ending.Q<Label>("ending-2"), "ending.2");
            Localized.Bind(ending.Q<Label>("ending-hints"), Texts.Get("ui.ending_hints"), session.State.TotalHintsUsed);
            ending.AddToClassList("open");

            for (float t = 0; t < whiteSeconds; t += Time.deltaTime)
            {
                ending.style.opacity = Mathf.SmoothStep(0f, 1f, t / whiteSeconds);
                yield return null;
            }
            ending.style.opacity = 1f;

            foreach (var name in new[] { "ending-1", "ending-2", "ending-hints" })
            {
                ending.Q(name).AddToClassList("shown");
                yield return new WaitForSeconds(lineSeconds);
            }
            finished = true;
        }
    }
}
