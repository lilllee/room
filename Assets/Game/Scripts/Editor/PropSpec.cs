using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Workshop.EditorTools
{
    /// <summary>
    /// Reads the built room and writes <c>tools/blender/spec/props.json</c>: for every prop its outer size, the named
    /// moving parts, where other props sit on it, and its lights. The Blender scripts check their models against it.
    /// All numbers are metres in the prop's own frame (origin on the floor in front of the wall, +X right, +Y up, -Z into the room).
    /// </summary>
    public static class PropSpec
    {
        public const string SpecPath = "tools/blender/spec/props.json";
        const string ShellId = "room_shell";
        const string ShellRoot = "Room";

        // Part names from Assets/Game/Art/README.md.
        static readonly Dictionary<string, string[]> PartNames = new()
        {
            ["door"] = new[] { "Door" },
            ["wall_clock"] = new[] { "HourHand", "MinuteHand", "PendulumDoor" },
            ["bookshelf"] = new[] { "Book_sun", "Book_wave", "Book_tree", "Book_moon", "Panel" },
            ["workbench"] = new[] { "Drawer" },
            ["music_box"] = new[] { "Lamp0", "Lamp1", "Lamp2", "Lamp3", "Crank" },
            ["painting"] = new[] { "Canvas", "Lens" },
            ["safe"] = new[] { "Door", "Dial0", "Dial1", "Dial2", "Dial3", "Handle" },
        };

        // Items, notes and trinkets are held to the smaller triangle budget.
        static readonly HashSet<string> Small = new()
        {
            "crank", "door_key", "small_key", "magnifier", "pocket_watch", "gear_jar",
            "note1", "note2", "note3", "note4",
        };

        /// <summary>Batch entry point.</summary>
        public static void Export()
        {
            string json = Describe(RoomBuilder.DefaultScenePath);
            string path = Path.GetFullPath(Path.Combine(Application.dataPath, "..", SpecPath));
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            File.WriteAllText(path, json);
            Debug.Log($"[PropSpec] Wrote {path}");
        }

        public static string Describe(string scenePath)
        {
            EditorSceneManager.OpenScene(scenePath, OpenSceneMode.Single);

            var props = FindProps();
            // RoomBuilder poses the clock hands at the start time; the spec wants the README rest pose (pointing +Y).
            foreach (string hand in new[] { "HourHand", "MinuteHand" })
            {
                var part = props.TryGetValue("wall_clock", out var clock) ? ArtKit.Part(clock.Art, hand) : null;
                if (part != null) part.localRotation = Quaternion.identity;
            }
            var roots = new HashSet<Transform>(props.Values.Select(p => p.Root));
            var anchors = props.Keys.ToDictionary(id => id, _ => new SortedDictionary<string, Vector3>(StringComparer.Ordinal));
            var lights = props.Keys.ToDictionary(id => id, _ => new List<Vector3>());

            foreach (var (id, prop) in props)
            {
                if (id == ShellId)
                {
                    foreach (var (otherId, other) in props.Where(p => p.Key != ShellId))
                        anchors[id][otherId] = prop.Root.InverseTransformPoint(other.Root.position);
                    continue;
                }
                var owner = OwnerOf(prop.Root.parent, roots);
                if (owner != null)
                    anchors[props.First(p => p.Value.Root == owner).Key][id] = owner.InverseTransformPoint(prop.Root.position);
            }

            foreach (var light in UnityEngine.Object.FindObjectsByType<Light>(FindObjectsInactive.Include, FindObjectsSortMode.None))
            {
                var owner = OwnerOf(light.transform, roots);
                string id = owner != null
                    ? props.First(p => p.Value.Root == owner).Key
                    : props.Keys.FirstOrDefault(k => string.Equals(k, light.name, StringComparison.OrdinalIgnoreCase));
                if (id == null || id == ShellId) continue;
                lights[id].Add(props[id].Root.InverseTransformPoint(light.transform.position));
            }

            var sb = new StringBuilder("{\n");
            var ids = props.Keys.OrderBy(k => k, StringComparer.Ordinal).ToList();
            for (int i = 0; i < ids.Count; i++)
            {
                string id = ids[i];
                var prop = props[id];
                var bounds = Bounds(prop.Root, roots, prop.Root, prop.Art.GetComponentsInChildren<Renderer>(true));
                sb.Append($"  \"{id}\": {{\n");
                sb.Append($"    \"size\": {Vec(bounds.size)},\n");
                sb.Append($"    \"center\": {Vec(bounds.center)},\n");
                sb.Append($"    \"small\": {(Small.Contains(id) ? "true" : "false")},\n");
                sb.Append($"    \"parts\": {Parts(id, prop, roots)},\n");
                sb.Append($"    \"anchors\": {Map(anchors[id].Select(a => (a.Key, Vec(a.Value))))},\n");
                sb.Append($"    \"lights\": [{string.Join(", ", lights[id].OrderBy(l => l.y).ThenBy(l => l.x).ThenBy(l => l.z).Select(Vec))}]\n");
                sb.Append(i < ids.Count - 1 ? "  },\n" : "  }\n");
            }
            return sb.Append("}\n").ToString();
        }

        readonly struct Prop
        {
            public Prop(Transform root, GameObject art) { Root = root; Art = art; }
            public Transform Root { get; }
            public GameObject Art { get; }
        }

        /// <summary>A prop is a logic root whose first child is its art prefab; the room shell is the art itself.</summary>
        static Dictionary<string, Prop> FindProps()
        {
            var result = new Dictionary<string, Prop>();
            foreach (var t in UnityEngine.Object.FindObjectsByType<Transform>(FindObjectsInactive.Include, FindObjectsSortMode.None))
            {
                if (!PrefabUtility.IsOutermostPrefabInstanceRoot(t.gameObject)) continue;
                bool shell = t.parent != null && t.parent.name == ShellRoot;
                var root = shell ? t : t.parent;
                result[shell ? t.name : root.name] = new Prop(root, t.gameObject);
            }
            return result;
        }

        static string Parts(string id, Prop prop, HashSet<Transform> roots)
        {
            if (!PartNames.TryGetValue(id, out var names)) return "{}";
            var entries = new List<(string, string)>();
            foreach (string name in names.OrderBy(n => n, StringComparer.Ordinal))
            {
                var part = ArtKit.Part(prop.Art, name);
                if (part == null) continue;
                var bounds = Bounds(prop.Root, roots, prop.Root, part.GetComponentsInChildren<Renderer>(true));
                var rotation = Quaternion.Inverse(prop.Root.rotation) * part.rotation;
                entries.Add((name,
                    $"{{ \"pivot\": {Vec(prop.Root.InverseTransformPoint(part.position))}, \"euler\": {Euler(rotation)}, " +
                    $"\"size\": {Vec(bounds.size)}, \"center\": {Vec(bounds.center)} }}"));
            }
            return Map(entries);
        }

        /// <summary>Nearest ancestor (or self) that is a prop root.</summary>
        static Transform OwnerOf(Transform t, HashSet<Transform> roots)
        {
            for (; t != null; t = t.parent)
                if (roots.Contains(t)) return t;
            return null;
        }

        /// <summary>
        /// Exact bounds of <paramref name="renderers"/> in <paramref name="space"/>'s frame, ignoring renderers that
        /// belong to a prop placed on it (a key lying in a drawer is not part of the drawer).
        /// </summary>
        static Bounds Bounds(Transform space, HashSet<Transform> roots, Transform owner, IEnumerable<Renderer> renderers)
        {
            Bounds? result = null;
            foreach (var r in renderers)
            {
                if (OwnerOf(r.transform, roots) != owner) continue;
                var local = r.localBounds;
                for (int i = 0; i < 8; i++)
                {
                    var corner = local.center + Vector3.Scale(local.extents, new Vector3(
                        (i & 1) == 0 ? -1 : 1, (i & 2) == 0 ? -1 : 1, (i & 4) == 0 ? -1 : 1));
                    var point = space.InverseTransformPoint(r.transform.TransformPoint(corner));
                    if (result is { } acc) { acc.Encapsulate(point); result = acc; }
                    else result = new Bounds(point, Vector3.zero);
                }
            }
            return result ?? new Bounds();
        }

        static string Map(IEnumerable<(string Key, string Value)> entries)
        {
            var list = entries.ToList();
            if (list.Count == 0) return "{}";
            return "{\n" + string.Join(",\n", list.Select(e => $"      \"{e.Key}\": {e.Value}")) + "\n    }";
        }

        static string Vec(Vector3 v) => $"[{Num(v.x)}, {Num(v.y)}, {Num(v.z)}]";

        static string Euler(Quaternion q)
        {
            var e = q.eulerAngles;
            return Vec(new Vector3(Wrap(e.x), Wrap(e.y), Wrap(e.z)));
        }

        static float Wrap(float degrees) => degrees > 180f ? degrees - 360f : degrees;

        static string Num(float value)
        {
            double rounded = Math.Round(value, 4);
            if (rounded == 0) rounded = 0; // no "-0"
            return rounded.ToString("0.####", CultureInfo.InvariantCulture);
        }
    }
}
