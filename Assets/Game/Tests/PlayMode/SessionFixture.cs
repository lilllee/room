using System.Collections.Generic;
using System.IO;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.Localization;
using Workshop.Content;

namespace Workshop.Tests
{
    /// <summary>Base for play-mode tests: an isolated save path and a fresh session per test.</summary>
    public abstract class SessionFixture
    {
        protected readonly List<string> Messages = new();
        protected GameSession Session;
        readonly List<Object> spawned = new();
        string saveDir;

        [SetUp]
        public void SetUpSession()
        {
            saveDir = Path.Combine(Application.temporaryCachePath, "PlayModeTests");
            if (Directory.Exists(saveDir)) Directory.Delete(saveDir, true);
            GameSession.SavePathOverride = Path.Combine(saveDir, "save.json");
            Session = StartSession(continueSave: false);
        }

        [TearDown]
        public void TearDownSession()
        {
            foreach (var obj in spawned)
                if (obj != null) Object.DestroyImmediate(obj);
            spawned.Clear();
            GameSession.SavePathOverride = null;
            if (Directory.Exists(saveDir)) Directory.Delete(saveDir, true);
        }

        protected GameSession StartSession(bool continueSave)
        {
            if (Session != null) Object.DestroyImmediate(Session.gameObject);
            GameSession.PendingContinue = continueSave;
            Session = Spawn<GameSession>("Session");
            Session.Message += text => Messages.Add(text.TableEntryReference.Key);
            return Session;
        }

        protected T Spawn<T>(string name) where T : Component
        {
            var go = new GameObject(name);
            spawned.Add(go);
            return go.AddComponent<T>();
        }

        protected ItemDef Item(string id)
        {
            var item = ScriptableObject.CreateInstance<ItemDef>();
            item.id = id;
            item.description = Text($"item.{id}.desc");
            spawned.Add(item);
            return item;
        }

        protected PuzzleDef Puzzle(string id, string flag)
        {
            var puzzle = ScriptableObject.CreateInstance<PuzzleDef>();
            puzzle.id = id;
            puzzle.solvedFlag = flag;
            spawned.Add(puzzle);
            return puzzle;
        }

        protected static LocalizedString Text(string key) => Texts.Get(key);

        protected string LastMessage => Messages.Count > 0 ? Messages[^1] : null;
    }
}
