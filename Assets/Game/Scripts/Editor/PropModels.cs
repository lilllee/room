using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace Workshop.EditorTools
{
    /// <summary>
    /// Turns the imported Blender models (Art/Models/&lt;id&gt;.fbx, see ModelImport) into the art prefabs RoomBuilder
    /// places: Props/&lt;id&gt;.prefab, Props/note1..note4 from note.fbx, Room/room_shell.prefab. A model's COL_&lt;name&gt;
    /// boxes become BoxColliders on their parent and are removed; renderers with a material whose table entry has
    /// "shadows": false cast none. The prefabs carry no placeholder label, so RoomBuilder never regenerates them.
    /// </summary>
    public static class PropModels
    {
        public const string DefaultModelsDir = "Assets/Game/Art/Models";
        public const string ColPrefix = "COL_";
        const string NoteModel = "note";
        const int NoteCount = 4;
        const string RoomShell = "room_shell";

        /// <summary>Batch entry point: syncs the kit materials, then rebuilds every model's prefab.</summary>
        public static void Build()
        {
            MaterialKit.Apply();
            BuildAll(DefaultModelsDir, RoomBuilder.DefaultArtRoot);
        }

        /// <summary>Builds the prefabs of every .fbx in <paramref name="modelsDir"/> under <paramref name="artRoot"/>.</summary>
        public static void BuildAll(string modelsDir, string artRoot)
        {
            var table = MaterialKit.Load();
            foreach (var model in Directory.GetFiles(modelsDir, "*.fbx").Select(p => p.Replace('\\', '/')).OrderBy(p => p))
            {
                // A model imported before its kit material existed kept Unity's own; importing again maps it.
                AssetDatabase.ImportAsset(model, ImportAssetOptions.ForceUpdate);
                foreach (var prefabPath in PrefabPaths(Path.GetFileNameWithoutExtension(model), artRoot))
                    Build(model, prefabPath, table);
            }
            AssetDatabase.SaveAssets();
        }

        /// <summary>Where the model <paramref name="id"/> goes: one note model serves four prefabs, the room shell
        /// lives in Room, every other model in Props.</summary>
        static IEnumerable<string> PrefabPaths(string id, string artRoot) => id switch
        {
            NoteModel => Enumerable.Range(1, NoteCount).Select(i => $"{artRoot}/Props/{NoteModel}{i}.prefab"),
            RoomShell => new[] { $"{artRoot}/Room/{RoomShell}.prefab" },
            _ => new[] { $"{artRoot}/Props/{id}.prefab" },
        };

        /// <summary>Builds one prefab from one imported model and returns the prefab asset. Throws, saving nothing,
        /// when a slot is not a kit material.</summary>
        public static GameObject Build(string modelPath, string prefabPath) =>
            Build(modelPath, prefabPath, MaterialKit.Load());

        static GameObject Build(string modelPath, string prefabPath, IReadOnlyDictionary<string, MaterialKit.Entry> table)
        {
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(modelPath);
            if (model == null)
                throw new FileNotFoundException($"No imported model at {modelPath}");

            var root = Object.Instantiate(model);
            try
            {
                root.name = Path.GetFileNameWithoutExtension(prefabPath);
                CollidersFromColBoxes(root);
                CheckMaterialsAndShadows(root, table, modelPath);

                Directory.CreateDirectory(Path.GetDirectoryName(prefabPath));
                var prefab = PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
                // Saving over a placeholder keeps its .meta, labels included.
                var labels = AssetDatabase.GetLabels(prefab);
                if (labels.Contains(ArtKit.PlaceholderLabel))
                    AssetDatabase.SetLabels(prefab, labels.Where(l => l != ArtKit.PlaceholderLabel).ToArray());
                return prefab;
            }
            finally
            {
                Object.DestroyImmediate(root);
            }
        }

        /// <summary>Each COL_ box becomes a BoxCollider on its parent, fitted to the box mesh in the parent's frame
        /// (the kit keeps boxes axis-aligned there); the COL_ object and its mesh go.</summary>
        static void CollidersFromColBoxes(GameObject root)
        {
            var cols = root.GetComponentsInChildren<Transform>(true)
                .Where(t => t.name.StartsWith(ColPrefix, StringComparison.Ordinal)).ToArray();
            foreach (var col in cols)
            {
                if (col == root.transform || !col.TryGetComponent(out MeshFilter filter) || filter.sharedMesh == null)
                    throw new InvalidOperationException($"{col.name}: a COL_ box must be a mesh under the prop's root");
                var owner = col.parent;
                var mesh = filter.sharedMesh.bounds;
                Bounds? fitted = null;
                for (int i = 0; i < 8; i++)
                {
                    var corner = mesh.center + Vector3.Scale(mesh.extents,
                        new Vector3((i & 1) == 0 ? -1 : 1, (i & 2) == 0 ? -1 : 1, (i & 4) == 0 ? -1 : 1));
                    var local = owner.InverseTransformPoint(col.TransformPoint(corner));
                    if (fitted is { } acc) { acc.Encapsulate(local); fitted = acc; }
                    else fitted = new Bounds(local, Vector3.zero);
                }
                var box = owner.gameObject.AddComponent<BoxCollider>();
                box.center = fitted.Value.center;
                box.size = fitted.Value.size;
            }
            foreach (var col in cols)
                Object.DestroyImmediate(col.gameObject);
        }

        /// <summary>Checks every slot is the kit material of its name and turns shadows off where the table says so.</summary>
        static void CheckMaterialsAndShadows(GameObject root, IReadOnlyDictionary<string, MaterialKit.Entry> table, string modelPath)
        {
            var problems = new List<string>();
            foreach (var r in root.GetComponentsInChildren<Renderer>(true))
            {
                bool casts = true;
                foreach (var m in r.sharedMaterials)
                {
                    string expected = m != null ? $"{MaterialKit.DefaultMaterialsDir}/{m.name}.mat" : null;
                    if (m == null || !table.TryGetValue(m.name, out var entry) || AssetDatabase.GetAssetPath(m) != expected)
                    {
                        problems.Add($"'{r.name}' uses '{(m != null ? m.name : "no material")}', not a kit material " +
                                     $"in {MaterialKit.DefaultMaterialsDir} (materials.json)");
                        continue;
                    }
                    casts &= entry.shadows;
                }
                if (!casts)
                    r.shadowCastingMode = ShadowCastingMode.Off;
            }
            if (problems.Count > 0)
                throw new InvalidOperationException($"{modelPath}: {string.Join("; ", problems)}. Name every Blender " +
                                                    "slot after a materials.json entry and run MaterialKit.Apply.");
        }
    }
}
