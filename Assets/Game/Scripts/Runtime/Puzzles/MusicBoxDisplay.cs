using Workshop.Audio;
using System.Collections;
using UnityEngine;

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

        public void Play()
        {
            if (playing != null)
                StopCoroutine(playing);
            playing = StartCoroutine(PlayRoutine());
            AudioService.PlayMusicBox();
        }

        IEnumerator PlayRoutine()
        {
            block ??= new MaterialPropertyBlock();
            foreach (int symbol in Symbols.SafeCode)
            {
                SetLit(symbol, true);
                yield return new WaitForSeconds(litTime);
                SetLit(symbol, false);
                yield return new WaitForSeconds(interval - litTime);
            }
            playing = null;
        }

        void SetLit(int symbol, bool lit)
        {
            if (symbol >= symbolLamps.Length || symbolLamps[symbol] == null)
                return;
            var lamp = symbolLamps[symbol];
            lamp.GetPropertyBlock(block);
            block.SetColor(EmissionColor, lit ? glow : Color.black);
            lamp.SetPropertyBlock(block);
        }
    }
}
