using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;
using Workshop.View;

namespace Workshop
{
    /// <summary>Scene changes between the title and the room, always through black.</summary>
    public static class SceneFlow
    {
        public const string TitleScene = "Title";
        public const string RoomScene = "Room01";

        /// <summary>True when the scene being entered should fade in from black.</summary>
        public static bool ArrivingFromBlack { get; private set; }

        public static IEnumerator ToRoom(IFader fader, bool continueSave)
        {
            GameSession.PendingContinue = continueSave;
            yield return Leave(fader, RoomScene);
        }

        public static IEnumerator ToTitle(IFader fader) => Leave(fader, TitleScene);

        public static void ConsumeArrival() => ArrivingFromBlack = false;

        static IEnumerator Leave(IFader fader, string scene)
        {
            if (fader != null)
                yield return fader.FadeOut(0.6f);
            ArrivingFromBlack = true;
            SceneManager.LoadScene(scene);
        }
    }
}
