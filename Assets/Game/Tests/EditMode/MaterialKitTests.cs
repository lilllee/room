using System.IO;
using System.Linq;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;
using Workshop.EditorTools;

namespace Workshop.Tests
{
    public class MaterialKitTests
    {
        const string Temp = "Assets/Game/Tests/Temp";
        const string KitDir = Temp + "/kit";
        const string MatDir = Temp + "/Materials";
        const string TablePath = Temp + "/materials.json";

        [SetUp]
        public void SetUp()
        {
            AssetDatabase.DeleteAsset(Temp);
            Directory.CreateDirectory(KitDir);
            Directory.CreateDirectory(MatDir);
        }

        [TearDown]
        public void TearDown() => AssetDatabase.DeleteAsset(Temp);

        static string Row(string name, bool maps = false, bool transparent = false, string normal = "") =>
            "{\"name\":\"" + name + "\",\"color\":[0.5,0.5,0.5],\"metallic\":0.35,\"smoothness\":0.55,\"maps\":" +
            (maps ? "true" : "false") + ",\"emission\":[0,0,0],\"shadows\":true,\"transparent\":" +
            (transparent ? "true" : "false") + ",\"texture\":\"\",\"cutout\":false,\"normal\":\"" + normal + "\"}";

        static void WriteTable(params string[] rows) =>
            File.WriteAllText(TablePath, "{\"materials\":[" + string.Join(",", rows) + "]}");

        static void WritePng(string path)
        {
            var tex = new Texture2D(4, 4);
            File.WriteAllBytes(path, tex.EncodeToPNG());
            Object.DestroyImmediate(tex);
            AssetDatabase.ImportAsset(path);
        }

        static Material Apply(string name)
        {
            MaterialKit.Apply(TablePath, KitDir, MatDir);
            return AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/{name}.mat");
        }

        /// <summary>Runs Apply twice: the second run rewrites existing assets, the path every later Apply takes
        /// (a newly created material is also initialised by URP's import postprocessor, which hides bugs).</summary>
        static void ApplyOverExisting()
        {
            MaterialKit.Apply(TablePath, KitDir, MatDir);
            MaterialKit.Apply(TablePath, KitDir, MatDir);
        }

        /// <summary>URP Lit's own material validation: the pass Unity runs on a material whenever it loads it.</summary>
        static void UrpValidate(Material mat)
        {
            var gui = System.AppDomain.CurrentDomain.GetAssemblies()
                .Select(a => a.GetType("UnityEditor.Rendering.Universal.ShaderGUI.LitShader", false))
                .First(t => t != null);
            ((ShaderGUI)System.Activator.CreateInstance(gui, true)).ValidateMaterial(mat);
        }

        static string Serialized(Material mat) => EditorJsonUtility.ToJson(mat, true);

        static string FirstDifference(string a, string b)
        {
            var x = a.Split('\n');
            var y = b.Split('\n');
            for (int i = 0; i < System.Math.Min(x.Length, y.Length); i++)
                if (x[i] != y[i])
                    return $"line {i}: '{x[i].Trim()}' became '{y[i].Trim()}'";
            return x.Length == y.Length ? "" : "length differs";
        }

        static string FullTable() =>
            "{\"materials\":[" + string.Join(",",
                Row("walnut", maps: true), Row("brass"), Row("clear_glass", transparent: true),
                Row("bulb").Replace("\"emission\":[0,0,0]", "\"emission\":[1.5,0.9,0.4]"),
                Row("symbol_star").Replace("\"texture\":\"\"", "\"texture\":\"symbol_star\"")
                    .Replace("\"cutout\":false", "\"cutout\":true,\"emission_map\":true"),
                Row("book_red", normal: "leather")) + "]}";

        [Test]
        public void Apply_SetsMetallicAsScalar_WithoutGlossMap()
        {
            WriteTable(Row("brass"));
            var mat = Apply("brass");
            Assert.AreEqual(0.35f, mat.GetFloat("_Metallic"), 1e-4f);
            Assert.IsNull(mat.GetTexture("_MetallicGlossMap"));
        }

        [Test]
        public void Apply_WithMaps_UsesAlbedoAlphaForSmoothness_AndNormalMap()
        {
            WriteTable(Row("walnut", maps: true));
            WritePng($"{KitDir}/walnut_albedo.png");
            WritePng($"{KitDir}/walnut_normal.png");
            var mat = Apply("walnut");
            Assert.AreEqual(1f, mat.GetFloat("_SmoothnessTextureChannel"));
            Assert.IsNotNull(mat.GetTexture("_BaseMap"));
            Assert.IsNotNull(mat.GetTexture("_BumpMap"));
            Assert.IsTrue(mat.IsKeywordEnabled("_NORMALMAP"));
            Assert.AreEqual(Vector2.one, mat.GetTextureScale("_BaseMap"));
            Assert.AreEqual(Color.white, mat.GetColor("_BaseColor"), "baked albedo carries the colour, no tint");
            Assert.AreEqual(1f, mat.GetFloat("_Smoothness"), 1e-4f);
        }

        [Test]
        public void Apply_WithMaps_EnablesAlbedoAlphaSmoothness_AndUrpValidationKeepsIt()
        {
            WriteTable(Row("walnut", maps: true));
            MaterialKit.Apply(TablePath, KitDir, MatDir);              // before the bake: table smoothness
            WritePng($"{KitDir}/walnut_albedo.png");
            MaterialKit.Apply(TablePath, KitDir, MatDir);              // the bake lands: smoothness from alpha
            var mat = AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/walnut.mat");
            Assert.IsTrue(mat.IsKeywordEnabled("_SMOOTHNESS_TEXTURE_ALBEDO_CHANNEL_A"),
                "without the keyword URP Lit reads _Smoothness (1) and the material renders mirror-smooth");
            UrpValidate(mat);
            Assert.IsTrue(mat.IsKeywordEnabled("_SMOOTHNESS_TEXTURE_ALBEDO_CHANNEL_A"));
        }

        [Test]
        public void Apply_WithoutMaps_LeavesAlbedoAlphaSmoothnessOff()
        {
            WriteTable(Row("brass"));
            ApplyOverExisting();
            Assert.IsFalse(AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/brass.mat")
                .IsKeywordEnabled("_SMOOTHNESS_TEXTURE_ALBEDO_CHANNEL_A"));
        }

        [Test]
        public void Apply_EmissionKeyword_SurvivesUrpValidation()
        {
            WriteTable(Row("cream"), Row("bulb").Replace("\"emission\":[0,0,0]", "\"emission\":[1.5,0.9,0.4]"));
            ApplyOverExisting();
            foreach (var name in new[] { "cream", "bulb" })
            {
                var mat = AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/{name}.mat");
                UrpValidate(mat);
                Assert.IsTrue(mat.IsKeywordEnabled("_EMISSION"),
                    name + ": Highlight's _EmissionColor boost needs _EMISSION even when the table emission is black");
            }
        }

        [Test]
        public void Apply_LeavesNothingForUrpValidationToChange()
        {
            File.WriteAllText(TablePath, FullTable());
            WritePng($"{KitDir}/walnut_albedo.png");
            WritePng($"{KitDir}/walnut_normal.png");
            WritePng($"{KitDir}/leather_normal.png");
            ApplyOverExisting();
            foreach (var name in new[] { "walnut", "brass", "clear_glass", "bulb", "symbol_star", "book_red" })
            {
                var mat = AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/{name}.mat");
                var before = Serialized(mat);
                UrpValidate(mat);
                Assert.AreEqual("", FirstDifference(before, Serialized(mat)),
                    name + ": Unity re-validates on every load, so any change here dirties the committed .mat");
            }
        }

        [Test]
        public void Apply_MirrorsTheBaseMapIntoTheLegacyMainTex()
        {
            WriteTable(Row("walnut", maps: true), Row("brass"));
            WritePng($"{KitDir}/walnut_albedo.png");
            ApplyOverExisting();
            var walnut = AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/walnut.mat");
            Assert.AreEqual(walnut.GetTexture("_BaseMap"), walnut.GetTexture("_MainTex"));
            Assert.AreEqual(Vector2.one, walnut.GetTextureScale("_MainTex"));
            Assert.IsNull(AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/brass.mat").GetTexture("_MainTex"));
        }

        [Test]
        public void Apply_WithMaps_LeavesSlotsEmpty_WhenKitMapsAreMissing()
        {
            WriteTable(Row("walnut", maps: true));
            var mat = Apply("walnut");
            Assert.IsNull(mat.GetTexture("_BaseMap"));
            Assert.IsNull(mat.GetTexture("_BumpMap"));
            Assert.IsFalse(mat.IsKeywordEnabled("_NORMALMAP"));
            Assert.AreEqual(0.5f, mat.GetColor("_BaseColor").r, 1e-4f, "table colour until the bake exists");
            Assert.AreEqual(0.55f, mat.GetFloat("_Smoothness"), 1e-4f);
            Assert.AreEqual(0f, mat.GetFloat("_SmoothnessTextureChannel"));
        }

        [Test]
        public void Apply_ReceiveShadowsOff_FollowsTheTableField()
        {
            WriteTable(Row("clock_face").Replace("\"cutout\":false", "\"cutout\":false,\"receive_shadows_off\":true"), Row("walnut"));
            ApplyOverExisting();
            var face = AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/clock_face.mat");
            var wood = AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/walnut.mat");
            Assert.AreEqual(0f, face.GetFloat("_ReceiveShadows"));
            Assert.IsTrue(face.IsKeywordEnabled("_RECEIVE_SHADOWS_OFF"), "URP Lit skips shadow sampling only under this keyword");
            Assert.AreEqual(1f, wood.GetFloat("_ReceiveShadows"), "a row without the field receives shadows");
            Assert.IsFalse(wood.IsKeywordEnabled("_RECEIVE_SHADOWS_OFF"));
        }

        [Test]
        public void Apply_EmissionMap_FollowsTheTableField()
        {
            var lit = Row("symbol_star").Replace("\"texture\":\"\"", "\"texture\":\"symbol_star\"")
                .Replace("\"cutout\":false", "\"cutout\":true,\"emission_map\":true");
            var engraved = Row("symbol_engraved_star").Replace("\"texture\":\"\"", "\"texture\":\"symbol_star\"");
            WriteTable(lit, engraved);
            MaterialKit.Apply(TablePath, KitDir, MatDir);
            Assert.IsNotNull(AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/symbol_star.mat").GetTexture("_EmissionMap"));
            Assert.IsNull(AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/symbol_engraved_star.mat").GetTexture("_EmissionMap"));
        }

        [Test]
        public void Apply_WithoutMaps_UsesSharedNormalMap_WhenTheTableNamesOne()
        {
            WriteTable(Row("book_red", normal: "leather"), Row("book_blue"));
            WritePng($"{KitDir}/leather_normal.png");
            MaterialKit.Apply(TablePath, KitDir, MatDir);
            var red = AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/book_red.mat");
            var blue = AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/book_blue.mat");
            Assert.IsNotNull(red.GetTexture("_BumpMap"));
            Assert.IsTrue(red.IsKeywordEnabled("_NORMALMAP"));
            Assert.IsNull(red.GetTexture("_BaseMap"), "colour stays scalar so spine colours remain clues");
            Assert.IsNull(blue.GetTexture("_BumpMap"));
        }

        [Test]
        public void Apply_Transparent_RendersInTransparentQueue()
        {
            WriteTable(Row("clear_glass", transparent: true));
            Assert.GreaterOrEqual(Apply("clear_glass").renderQueue, 3000);
        }

        [Test]
        public void Apply_WritesEmissionColour_BlackWhenTheTableHasNone()
        {
            WriteTable(Row("cream"), Row("bulb").Replace("\"emission\":[0,0,0]", "\"emission\":[1.5,0.9,0.4]"));
            MaterialKit.Apply(TablePath, KitDir, MatDir);
            Assert.AreEqual(Color.black, AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/cream.mat").GetColor("_EmissionColor"));
            var glow = AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/bulb.mat").GetColor("_EmissionColor");
            Assert.AreEqual(1.5f, glow.r, 1e-3f);
        }

        [Test]
        public void Table_CoversEveryMaterialRoomArtUses()
        {
            var table = MaterialKit.Load();
            var missing = Directory.GetFiles("Assets/Game/Art/Materials", "*.mat")
                .Select(Path.GetFileNameWithoutExtension)
                .Where(n => !table.ContainsKey(n)).ToArray();
            Assert.IsEmpty(missing, "materials without a table entry: " + string.Join(", ", missing));
        }

        [Test]
        public void Table_KeepsClueTexturesOnTheirOwnMaterials()
        {
            var table = MaterialKit.Load();
            Assert.AreEqual("symbol_star", table["symbol_engraved_star"].texture);
            Assert.IsTrue(table["emblem_sun"].cutout);
            Assert.IsTrue(table["book_red"].normal == "leather" && !table["book_red"].maps);
        }

        [Test]
        public void CastsShadows_FalseForBulb()
        {
            Assert.IsFalse(MaterialKit.CastsShadows("bulb"));
            Assert.IsTrue(MaterialKit.CastsShadows("walnut"));
        }
    }
}
