using System.Collections;
using UnityEngine;
using Workshop.Audio;
using Workshop.Interaction;

namespace Workshop.Puzzles
{
    /// <summary>Lights the lid symbols one by one in the safe's order while the tune plays (P5).</summary>
    public sealed class MusicBoxDisplay : MonoBehaviour
    {
        static readonly int EmissionColor = Shader.PropertyToID("_EmissionColor");

        /// <summary>One renderer per symbol, indexed like <see cref="Symbols.All"/>.</summary>
        public Renderer[] symbolLamps = new Renderer[0];
        public Color glow = new(1.6f, 1.15f, 0.55f);
        /// <summary>Two bars of the tune per symbol (tools/gen_audio.py: 160 BPM, 4/4).</summary>
        public float interval = 3f;
        public float litTime = 2.4f;

        MaterialPropertyBlock block;
        Coroutine playing;

        public bool IsPlaying => playing != null;

        void Start()
        {
            // The lamps are the clue: hovering the box must not repaint them.
            if (TryGetComponent(out Highlight highlight))
                highlight.Exclude(symbolLamps);
        }

        void OnDisable()
        {
            playing = null;
            AllOff();
        }

        /// <summary>Plays from the first symbol; a replay mid-tune starts over with every lamp dark.</summary>
        public void Play()
        {
            if (playing != null)
                StopCoroutine(playing);
            AllOff();
            playing = StartCoroutine(PlayRoutine());
            AudioService.PlayMusicBox();
        }

        void AllOff()
        {
            for (int i = 0; i < symbolLamps.Length; i++)
                SetLit(i, false);
        }

        IEnumerator PlayRoutine()
        {
            foreach (int symbol in Symbols.SafeCode)
            {
                SetLit(symbol, true);
                yield return new WaitForSeconds(litTime);
                SetLit(symbol, false);
                yield return new WaitForSeconds(interval - litTime);
            }
            playing = null;
        }

        /// <summary>Lights or darkens one symbol (index into <see cref="Symbols.All"/>); ViewCapture's tune shot uses it too.</summary>
        public void SetLit(int symbol, bool lit)
        {
            if (symbol >= symbolLamps.Length || symbolLamps[symbol] == null)
                return;
            var lamp = symbolLamps[symbol];
            block ??= new MaterialPropertyBlock();
            lamp.GetPropertyBlock(block);
            block.SetColor(EmissionColor, lit ? glow : Color.black);
            lamp.SetPropertyBlock(block);
        }
    }
}
