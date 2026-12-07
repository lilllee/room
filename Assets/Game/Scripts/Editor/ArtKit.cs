using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace Workshop.EditorTools
{
    /// <summary>
    /// Helpers for the scene generator: URP materials, primitive shapes, and art prefabs the user can replace.
    /// An art prefab is generated only when its file is missing, so a replaced model is never overwritten.
    /// </summary>
    public sealed class ArtKit
    {
        public const string TextureRoot = "Assets/Game/Art/Textures";
        public const string PlaceholderLabel = "placeholder";

        readonly string artRoot;
        readonly bool rebuildPlaceholders;

        public ArtKit(string artRoot, bool rebuildPlaceholders)
        {
            this.artRoot = artRoot;
            this.rebuildPlaceholders = rebuildPlaceholders;
        }

        // ---------- materials ----------

        public Material Mat(string name, Color color, float smoothness = 0.3f, float metallic = 0f,
            string texture = null, Vector2? tiling = null, bool cutout = false, Color? emission = null)
        {
            string path = $"{artRoot}/Materials/{name}.mat";
            var existing = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (existing != null && !rebuildPlaceholders)
                return existing;

            var mat = existing ?? new Material(Shader.Find("Universal Render Pipeline/Lit"));
            mat.SetColor("_BaseColor", color);
            mat.SetFloat("_Smoothness", smoothness);
            mat.SetFloat("_Metallic", metallic);
            if (texture != null)
            {
                var tex = Tex(texture);
                mat.SetTexture("_BaseMap", tex);
                mat.SetTextureScale("_BaseMap", tiling ?? Vector2.one);
                if (emission.HasValue)
                    mat.SetTexture("_EmissionMap", tex);
            }
            if (cutout)
            {
                mat.SetFloat("_AlphaClip", 1f);
                mat.SetFloat("_Cutoff", 0.5f);
                mat.EnableKeyword("_ALPHATEST_ON");
            }
            // Emission stays enabled (black by default) so hover highlights and lamps can light it.
            mat.EnableKeyword("_EMISSION");
            mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.None;
            mat.SetColor("_EmissionColor", emission ?? Color.black);

            if (existing == null)
            {
                Directory.CreateDirectory(Path.GetDirectoryName(path));
                AssetDatabase.CreateAsset(mat, path);
            }
            EditorUtility.SetDirty(mat);
            return mat;
        }

        public static Texture2D Tex(string name)
        {
            string path = $"{TextureRoot}/{name}.png";
            var importer = (TextureImporter)AssetImporter.GetAtPath(path);
            if (importer == null)
                throw new FileNotFoundException($"Missing texture {path}; run tools/gen_textures.py");
            bool decal = name.StartsWith("emblem_") || name.StartsWith("symbol_") || name == "painting_lens";
            if (decal && (!importer.alphaIsTransparency || importer.wrapMode != TextureWrapMode.Clamp))
            {
                importer.alphaIsTransparency = true;
                importer.wrapMode = TextureWrapMode.Clamp;
                importer.SaveAndReimport();
            }
            // A kit emission map (kit/<name>, tools/blender/kit/bake.py ONCE) spans its quad once: clamped, so its top and
            // bottom rows do not bleed into each other, and uncompressed, so its smooth ramp does not band.
            bool once = name.StartsWith("kit/");
            if (once && (importer.wrapMode != TextureWrapMode.Clamp ||
                         importer.textureCompression != TextureImporterCompression.Uncompressed))
            {
                importer.wrapMode = TextureWrapMode.Clamp;
                importer.textureCompression = TextureImporterCompression.Uncompressed;
                importer.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }

        // ---------- primitives ----------

        public static GameObject Prim(PrimitiveType type, Transform parent, string name, Vector3 position,
            Vector3 scale, Material mat, Vector3 euler = default)
        {
            var go = GameObject.CreatePrimitive(type);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.localPosition = position;
            go.transform.localRotation = Quaternion.Euler(euler);
            go.transform.localScale = scale;
            go.GetComponent<Renderer>().sharedMaterial = mat;
            return go;
        }

        public static GameObject Box(Transform parent, string name, Vector3 position, Vector3 size, Material mat,
            Vector3 euler = default) => Prim(PrimitiveType.Cube, parent, name, position, size, mat, euler);

        /// <summary>A cylinder whose axis runs along local Y before <paramref name="euler"/> is applied.</summary>
        public static GameObject Cyl(Transform parent, string name, Vector3 position, float diameter, float length,
            Material mat, Vector3 euler = default) =>
            Prim(PrimitiveType.Cylinder, parent, name, position, new Vector3(diameter, length / 2f, diameter), mat, euler);

        public static GameObject Ball(Transform parent, string name, Vector3 position, float diameter, Material mat) =>
            Prim(PrimitiveType.Sphere, parent, name, position, Vector3.one * diameter, mat);

        /// <summary>A flat picture facing the viewer (local -Z), with no collider of its own.</summary>
        public static GameObject Decal(Transform parent, string name, Vector3 position, Vector2 size, Material mat,
            Vector3 euler = default)
        {
            var go = Prim(PrimitiveType.Quad, parent, name, position, new Vector3(size.x, size.y, 1f), mat, euler);
            UnityEngine.Object.DestroyImmediate(go.GetComponent<Collider>());
            return go;
        }

        public static GameObject Empty(Transform parent, string name, Vector3 position, Vector3 euler = default)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.localPosition = position;
            go.transform.localRotation = Quaternion.Euler(euler);
            return go;
        }

        // ---------- replaceable art ----------

        /// <summary>
        /// Instantiates <c>{artRoot}/{folder}/{id}.prefab</c> under <paramref name="parent"/>, first generating it with
        /// <paramref name="placeholder"/> when the file does not exist. Art without colliders gets a box fitted to it.
        /// </summary>
        public GameObject Art(string folder, string id, Transform parent, Action<Transform> placeholder)
        {
            string path = $"{artRoot}/{folder}/{id}.prefab";
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (prefab == null || (rebuildPlaceholders && HasPlaceholderLabel(prefab)))
                prefab = SavePlaceholder(path, id, placeholder);

            var instance = (GameObject)PrefabUtility.InstantiatePrefab(prefab, parent);
            instance.transform.localPosition = Vector3.zero;
            instance.transform.localRotation = Quaternion.identity;
            if (instance.GetComponentInChildren<Collider>() == null)
                FitBox(instance, LocalBounds(instance.transform, instance));
            return instance;
        }

        static GameObject SavePlaceholder(string path, string id, Action<Transform> placeholder)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            var root = new GameObject(id);
            placeholder(root.transform);
            var prefab = PrefabUtility.SaveAsPrefabAsset(root, path);
            UnityEngine.Object.DestroyImmediate(root);
            AssetDatabase.SetLabels(prefab, new[] { PlaceholderLabel });
            return prefab;
        }

        /// <summary>True when an instance made by <see cref="Art"/> comes from a generated placeholder prefab; model
        /// art (PropModels) and hand-made replacements carry no placeholder label.</summary>
        public static bool IsPlaceholder(GameObject artInstance) =>
            HasPlaceholderLabel(PrefabUtility.GetCorrespondingObjectFromSource(artInstance));

        static bool HasPlaceholderLabel(UnityEngine.Object asset) =>
            asset != null && AssetDatabase.GetLabels(asset).Contains(PlaceholderLabel);

        /// <summary>Finds a named moving part inside an art instance, warning when replacement art lacks it.</summary>
        public static Transform Part(GameObject art, string name)
        {
            var part = art.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == name);
            if (part == null)
                Debug.LogWarning($"[Art] '{art.name}' has no part named '{name}'. See Assets/Game/Art/README.md.");
            return part;
        }

        /// <summary>Renderer bounds of <paramref name="art"/>, expressed in <paramref name="space"/>'s local frame.</summary>
        public static Bounds LocalBounds(Transform space, GameObject art)
        {
            var renderers = art.GetComponentsInChildren<Renderer>(true);
            if (renderers.Length == 0)
                return new Bounds(Vector3.zero, Vector3.one * 0.1f);

            Bounds? result = null;
            foreach (var r in renderers)
            {
                var b = r.bounds;
                for (int i = 0; i < 8; i++)
                {
                    var corner = b.center + Vector3.Scale(b.extents, new Vector3(
                        (i & 1) == 0 ? -1 : 1, (i & 2) == 0 ? -1 : 1, (i & 4) == 0 ? -1 : 1));
                    var local = space.InverseTransformPoint(corner);
                    if (result is { } acc) { acc.Encapsulate(local); result = acc; }
                    else result = new Bounds(local, Vector3.zero);
                }
            }
            return result.Value;
        }

        public static BoxCollider FitBox(GameObject target, Bounds localBounds)
        {
            var box = target.AddComponent<BoxCollider>();
            box.center = localBounds.center;
            box.size = localBounds.size;
            return box;
        }
    }
}
