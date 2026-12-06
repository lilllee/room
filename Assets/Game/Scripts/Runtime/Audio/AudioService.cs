using UnityEngine;
using Workshop.Core;
using Workshop.Settings;

namespace Workshop.Audio
{
    /// <summary>
    /// Plays effects, the music box and the room ambience. Volumes follow the player's settings:
    /// effects use master x sfx, the music box and ambience use master x music.
    /// </summary>
    public sealed class AudioService : MonoBehaviour
    {
        const int Voices = 6;

        public AudioLibrary library;

        AudioSource[] voices;
        AudioSource music;
        AudioSource ambience;
        int nextVoice;

        public static AudioService Instance { get; private set; }

        /// <summary>Raised for every effect request, even with no service in the scene (tests, debugging).</summary>
        public static event System.Action<Sfx> Played;

        public bool AmbiencePlaying => ambience != null && ambience.isPlaying;
        public bool playAmbience = true;

        public static void Play(Sfx sfx)
        {
            Played?.Invoke(sfx);
            Instance?.PlayEffect(sfx);
        }
        public static void PlayMusicBox() => Instance?.PlayMusic();
        public static void StartAmbience() => Instance?.StartAmbienceLoop();

        void Awake()
        {
            Instance = this;
            voices = new AudioSource[Voices];
            for (int i = 0; i < Voices; i++)
                voices[i] = Source();
            music = Source();
            ambience = Source();
            ambience.loop = true;
            SettingsService.Applied += ApplyVolumes;
            ApplyVolumes(SettingsService.Current);
        }

        void Start()
        {
            if (playAmbience)
                StartAmbienceLoop();
        }

        void OnDestroy()
        {
            SettingsService.Applied -= ApplyVolumes;
            if (Instance == this)
                Instance = null;
        }

        AudioSource Source()
        {
            var source = gameObject.AddComponent<AudioSource>();
            source.playOnAwake = false;
            source.spatialBlend = 0f;
            return source;
        }

        void ApplyVolumes(SettingsData settings)
        {
            float effects = Gain(settings.master, settings.sfx);
            float background = Gain(settings.master, settings.music);
            foreach (var voice in voices)
                voice.volume = effects;
            music.volume = background;
            ambience.volume = background;
        }

        /// <summary>Two slider positions combined in decibels; either at zero is silence.</summary>
        static float Gain(float master, float channel)
        {
            float db = AudioMath.LinearToDb(master) + AudioMath.LinearToDb(channel);
            return db <= AudioMath.SilentDb ? 0f : Mathf.Pow(10f, db / 20f);
        }

        void PlayEffect(Sfx sfx)
        {
            var clip = library != null ? library.Clip(sfx) : null;
            if (clip == null)
                return;
            var voice = voices[nextVoice];
            nextVoice = (nextVoice + 1) % voices.Length;
            // A little pitch variation keeps repeated clicks from sounding mechanical.
            voice.pitch = sfx is Sfx.UiHover or Sfx.UiClick or Sfx.ClockTick or Sfx.DialTurn or Sfx.BookPush
                ? Random.Range(0.96f, 1.04f)
                : 1f;
            voice.clip = clip;
            voice.Play();
        }

        void PlayMusic()
        {
            if (library == null || library.musicBox == null)
                return;
            music.clip = library.musicBox;
            music.Play();
        }

        void StartAmbienceLoop()
        {
            if (library == null || library.ambience == null || ambience.isPlaying)
                return;
            ambience.clip = library.ambience;
            ambience.Play();
        }
    }
}
