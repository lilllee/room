using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering.Universal;
using Workshop.Content;

namespace Workshop.EditorTools
{
    /// <summary>
    /// Renders each item's art prefab into a transparent 256px inventory icon and assigns it to the ItemDef.
    /// Transparency comes from rendering twice, over black and over white.
    /// </summary>
    public static class IconBuilder
    {
        const string Folder = "Assets/Game/Art/Icons";
        const int Size = 256;

        public static void Build()
        {
            var room = AssetDatabase.LoadAssetAtPath<RoomDef>(ContentBuilder.Room01Path);
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            Directory.CreateDirectory(Folder);

            var cam = Studio();
            var ids = room.items.Select(i => i.id).ToList();
            var rendered = new List<string>();
            foreach (var id in ids)
            {
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>($"{RoomBuilder.DefaultArtRoot}/Props/{id}.prefab");
                if (prefab == null)
                {
                    Debug.LogWarning($"[Icons] No art for {id}; run RoomBuilder first.");
                    continue;
                }
                var instance = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
                File.WriteAllBytes($"{Folder}/{id}.png", Render(cam, instance).EncodeToPNG());
                Object.DestroyImmediate(instance);
                rendered.Add(id);
            }

            // Importing can unload loaded assets, so assign icons only after every import is done.
            foreach (var id in rendered)
            {
                string path = $"{Folder}/{id}.png";
                AssetDatabase.ImportAsset(path);
                var importer = (TextureImporter)AssetImporter.GetAtPath(path);
                importer.textureType = TextureImporterType.Sprite;
                importer.alphaIsTransparency = true;
                importer.mipmapEnabled = false;
                importer.SaveAndReimport();
            }
            room = AssetDatabase.LoadAssetAtPath<RoomDef>(ContentBuilder.Room01Path);
            foreach (var id in rendered)
            {
                var item = room.Item(id);
                item.icon = AssetDatabase.LoadAssetAtPath<Sprite>($"{Folder}/{id}.png");
                EditorUtility.SetDirty(item);
            }
            AssetDatabase.SaveAssets();
            Debug.Log($"[Icons] {rendered.Count} item icons.");
        }

        static Camera Studio()
        {
            var key = new GameObject("Key").AddComponent<Light>();
            key.type = LightType.Directional;
            key.color = new Color(1f, 0.9f, 0.78f);
            key.intensity = 1.1f;
            key.transform.rotation = Quaternion.Euler(55, -35, 0);
            var rim = new GameObject("Rim").AddComponent<Light>();
            rim.type = LightType.Directional;
            rim.color = new Color(0.7f, 0.78f, 1f);
            rim.intensity = 0.45f;
            rim.transform.rotation = Quaternion.Euler(30, 150, 0);
            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Flat;
            RenderSettings.ambientLight = new Color(0.24f, 0.22f, 0.2f);

            var cam = new GameObject("IconCamera").AddComponent<Camera>();
            cam.orthographic = true;
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.gameObject.AddComponent<UniversalAdditionalCameraData>().renderPostProcessing = false;
            return cam;
        }

        static Texture2D Render(Camera cam, GameObject subject)
        {
            var bounds = ArtKit.LocalBounds(subject.transform, subject);
            var center = subject.transform.TransformPoint(bounds.center);
            var direction = new Vector3(0.25f, 0.85f, -0.6f).normalized;
            cam.transform.position = center + direction * 2f;
            cam.transform.LookAt(center);
            cam.orthographicSize = bounds.extents.magnitude * 0.92f;
            cam.nearClipPlane = 0.01f;
            cam.farClipPlane = 5f;

            var overBlack = Shoot(cam, Color.black);
            var overWhite = Shoot(cam, Color.white);
            var result = new Texture2D(Size, Size, TextureFormat.RGBA32, false);
            var black = overBlack.GetPixels();
            var white = overWhite.GetPixels();
            var pixels = new Color[black.Length];
            for (int i = 0; i < pixels.Length; i++)
            {
                float alpha = Mathf.Clamp01(1f - ((white[i].r - black[i].r) + (white[i].g - black[i].g) + (white[i].b - black[i].b)) / 3f);
                pixels[i] = alpha > 0.001f
                    ? new Color(black[i].r / alpha, black[i].g / alpha, black[i].b / alpha, alpha)
                    : Color.clear;
            }
            result.SetPixels(pixels);
            result.Apply();
            Object.DestroyImmediate(overBlack);
            Object.DestroyImmediate(overWhite);
            return result;
        }

        static Texture2D Shoot(Camera cam, Color background)
        {
            var target = RenderTexture.GetTemporary(Size, Size, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB, 8);
            cam.backgroundColor = background;
            cam.targetTexture = target;
            cam.Render();
            cam.Render();
            RenderTexture.active = target;
            var texture = new Texture2D(Size, Size, TextureFormat.RGBA32, false);
            texture.ReadPixels(new Rect(0, 0, Size, Size), 0, 0);
            texture.Apply();
            cam.targetTexture = null;
            RenderTexture.active = null;
            RenderTexture.ReleaseTemporary(target);
            return texture;
        }
    }
}
