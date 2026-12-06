using System;
using System.Threading;
using UnityEditor;
using UnityEditor.PackageManager;
using UnityEngine;

namespace Workshop.EditorTools
{
    /// <summary>One-time project setup, run in batch mode.</summary>
    public static class Bootstrap
    {
        static readonly string[] Packages =
        {
            "com.unity.render-pipelines.universal",
            "com.unity.inputsystem",
            "com.unity.localization",
            "com.unity.test-framework",
        };

        public static void InstallPackages()
        {
            var request = Client.AddAndRemove(Packages);
            while (!request.IsCompleted)
                Thread.Sleep(100);

            if (request.Status != StatusCode.Success)
                throw new Exception($"Package install failed: {request.Error?.message}");

            foreach (var package in request.Result)
                Debug.Log($"[Bootstrap] {package.name} {package.version}");

            ConfigurePlayer();
        }

        static void ConfigurePlayer()
        {
            PlayerSettings.companyName = "KnowWhereSoft";
            PlayerSettings.productName = "The Clockmaker's Workshop";

            // 1 = Input System package only.
            var settings = new SerializedObject(
                Unsupported.GetSerializedAssetInterfaceSingleton("PlayerSettings"));
            settings.FindProperty("activeInputHandler").intValue = 1;
            settings.ApplyModifiedProperties();
            AssetDatabase.SaveAssets();
        }
    }
}
