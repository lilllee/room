using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.UIElements;

namespace Workshop.EditorTools
{
    /// <summary>Shared UI Toolkit assets: panel settings (1920x1080 reference, scale with screen) and the hover cursor.</summary>
    public static class UiAssets
    {
        const string Folder = "Assets/Game/UI";
        const string ThemePath = Folder + "/Runtime.tss";
        const string PanelPath = Folder + "/PanelSettings.asset";
        public const string HudPath = Folder + "/Hud.uxml";
        public const string PausePath = Folder + "/PauseMenu.uxml";
        public const string SettingsPath = Folder + "/Settings.uxml";
        public const string ConfirmPath = Folder + "/Confirm.uxml";
        public const string EndingPath = Folder + "/Ending.uxml";
        public const string TitlePath = Folder + "/Title.uxml";

        public static PanelSettings Panel()
        {
            if (!File.Exists(ThemePath))
            {
                File.WriteAllText(ThemePath, "@import url(\"unity-theme://default\");\n");
                AssetDatabase.ImportAsset(ThemePath);
            }

            var panel = AssetDatabase.LoadAssetAtPath<PanelSettings>(PanelPath);
            if (panel == null)
            {
                panel = ScriptableObject.CreateInstance<PanelSettings>();
                AssetDatabase.CreateAsset(panel, PanelPath);
            }
            panel.themeStyleSheet = AssetDatabase.LoadAssetAtPath<ThemeStyleSheet>(ThemePath);
            panel.scaleMode = PanelScaleMode.ScaleWithScreenSize;
            panel.referenceResolution = new Vector2Int(1920, 1080);
            panel.screenMatchMode = PanelScreenMatchMode.MatchWidthOrHeight;
            panel.match = 0.5f;
            EditorUtility.SetDirty(panel);
            return panel;
        }

        public static VisualTreeAsset Tree(string path) => AssetDatabase.LoadAssetAtPath<VisualTreeAsset>(path);

        public static Texture2D HoverCursor()
        {
            const string path = ArtKit.TextureRoot + "/cursor_hover.png";
            var importer = (TextureImporter)AssetImporter.GetAtPath(path);
            if (importer.textureType != TextureImporterType.Cursor)
            {
                importer.textureType = TextureImporterType.Cursor;
                importer.alphaIsTransparency = true;
                importer.mipmapEnabled = false;
                importer.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }
    }
}
