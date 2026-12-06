using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.AddressableAssets.Settings;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace Workshop.EditorTools
{
    /// <summary>Player builds. Every build regenerates all derived content first, so a build never ships stale scenes.</summary>
    public static class BuildScript
    {
        public const string MacPath = "Builds/mac/ClockmakersWorkshop.app";
        public const string WindowsPath = "Builds/win/ClockmakersWorkshop.exe";

        public static void BuildMac() => Build(BuildTarget.StandaloneOSX, MacPath);
        public static void BuildWindows() => Build(BuildTarget.StandaloneWindows64, WindowsPath);

        static void Build(BuildTarget target, string path)
        {
            // Addressables (the localization tables) take their build and load paths from the active target, so a
            // build made while another platform is active ships a catalog that points at the other platform's content.
            var group = BuildPipeline.GetBuildTargetGroup(target);
            if (EditorUserBuildSettings.activeBuildTarget != target && !EditorUserBuildSettings.SwitchActiveBuildTarget(group, target))
            {
                Debug.LogError($"[Build] could not switch the active build target to {target}");
                EditorApplication.Exit(1);
            }

            // Packages are pinned in Packages/manifest.json; reinstalling by name here could move them between builds.
            Pipeline.BuildAll();
            ConfigurePlayer();

            // Start clean: files from an earlier build would otherwise stay inside the new one.
            AddressableAssetSettings.CleanPlayerContent();
            string output = target == BuildTarget.StandaloneOSX ? path : Path.GetDirectoryName(path);
            if (Directory.Exists(output))
                Directory.Delete(output, recursive: true);

            var options = new BuildPlayerOptions
            {
                scenes = EditorBuildSettings.scenes.Where(s => s.enabled).Select(s => s.path).ToArray(),
                locationPathName = path,
                target = target,
                targetGroup = BuildPipeline.GetBuildTargetGroup(target),
                options = BuildOptions.None,
            };
            var report = BuildPipeline.BuildPlayer(options);
            var summary = report.summary;
            Debug.Log($"[Build] {target}: {summary.result}, {summary.totalErrors} errors, {summary.totalWarnings} warnings, " +
                      $"{summary.totalSize / (1024 * 1024)} MB, {summary.totalTime.TotalSeconds:F0}s -> {path}");
            if (summary.result != BuildResult.Succeeded)
                EditorApplication.Exit(1);
        }

        static void ConfigurePlayer()
        {
            PlayerSettings.companyName = "KnowWhereSoft";
            PlayerSettings.productName = "The Clockmaker's Workshop";
            PlayerSettings.bundleVersion = "0.1.0";
            PlayerSettings.SetApplicationIdentifier(UnityEditor.Build.NamedBuildTarget.Standalone, "com.knowwheresoft.clockmakersworkshop");
            PlayerSettings.fullScreenMode = FullScreenMode.FullScreenWindow;
            PlayerSettings.defaultIsNativeResolution = true;
            PlayerSettings.resizableWindow = true;
            PlayerSettings.runInBackground = false;
            PlayerSettings.visibleInBackground = true;
            PlayerSettings.colorSpace = ColorSpace.Linear;
            AssetDatabase.SaveAssets();
        }
    }
}
