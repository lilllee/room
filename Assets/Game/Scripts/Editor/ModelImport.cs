using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEditor.AssetImporters;
using UnityEngine;

namespace Workshop.EditorTools
{
    /// <summary>
    /// Import rules for the Blender props (tools/blender/run.sh &lt;id&gt; export) in Art/Models, and for the test
    /// fixtures: metres as exported, no animation, cameras, lights or mesh colliders, meshes not readable, and every
    /// material slot mapped by name to the kit material Art/Materials/&lt;name&gt;.mat (tools/blender/kit/materials.json).
    /// PropModels then turns each model into its prefab.
    /// </summary>
    public sealed class ModelImport : AssetPostprocessor
    {
        static readonly string[] Folders = { "Assets/Game/Art/Models/", "Assets/Game/Tests/Fixtures/" };

        /// <summary>Blender's suffix for a duplicate data-block name (walnut.001).</summary>
        static readonly Regex DuplicateSuffix = new(@"\.\d{3,}$");

        IReadOnlyDictionary<string, MaterialKit.Entry> table;

        public override uint GetVersion() => 2;

        static bool Handles(string path) =>
            path.EndsWith(".fbx", StringComparison.OrdinalIgnoreCase) &&
            Folders.Any(folder => path.StartsWith(folder, StringComparison.Ordinal));

        void OnPreprocessModel()
        {
            if (!Handles(assetPath))
                return;
            var importer = (ModelImporter)assetImporter;
            importer.globalScale = 1f;
            importer.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
            importer.importAnimation = false;
            importer.animationType = ModelImporterAnimationType.None;
            importer.importCameras = false;
            importer.importLights = false;
            importer.isReadable = false;
            importer.addCollider = false;
        }

        Material OnAssignMaterialModel(Material material, Renderer renderer)
        {
            // COL_ boxes carry no material and become BoxColliders (PropModels); Unity's default is fine for them.
            if (!Handles(assetPath) || renderer.name.StartsWith(PropModels.ColPrefix, StringComparison.Ordinal))
                return null;
            table ??= MaterialKit.Load();
            return KitMaterial(material.name, table, $"{assetPath} ({renderer.name})", context);
        }

        /// <summary>The kit material for a model's slot name, or null (with an error) when the table has no such
        /// entry or its .mat does not exist yet. During an import, pass the import's context: the model then
        /// depends on the .mat's import result (DependsOnArtifact, as Unity asks for an asset loaded through the
        /// AssetDatabase; a missing one counts too), so it reimports once the .mat appears, moves or changes.</summary>
        public static Material KitMaterial(string slotName, IReadOnlyDictionary<string, MaterialKit.Entry> table,
            string context, AssetImportContext import = null)
        {
            string name = DuplicateSuffix.Replace(slotName, "");
            if (!table.ContainsKey(name))
            {
                Debug.LogError($"[Art] {context}: material '{slotName}' is not in materials.json; name the Blender " +
                               "slot after a table entry.");
                return null;
            }
            string path = $"{MaterialKit.DefaultMaterialsDir}/{name}.mat";
            import?.DependsOnArtifact(path);
            var kit = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (kit == null)
                Debug.LogError($"[Art] {context}: {path} does not exist; run MaterialKit.Apply (the model " +
                               "reimports once it exists).");
            return kit;
        }
    }
}
