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

        static string Row(string name, bool maps = false, bool transparent = false, string normal = "", float alpha = 0.2f,
            bool decal = false, bool dustFilm = false) =>
            "{\"name\":\"" + name + "\",\"color\":[0.5,0.5,0.5],\"metallic\":0.35,\"smoothness\":0.55,\"maps\":" +
            (maps ? "true" : "false") + ",\"emission\":[0,0,0],\"shadows\":true,\"transparent\":" +
            (transparent ? "true,\"alpha\":" + alpha.ToString(System.Globalization.CultureInfo.InvariantCulture) : "false") +
            (decal ? ",\"decal\":true" : "") + (dustFilm ? ",\"dust_film\":true" : "") +
            ",\"texture\":\"\",\"cutout\":false,\"normal\":\"" + normal + "\"}";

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
                Row("aging", maps: true, transparent: true, alpha: 1f, decal: true),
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
            WritePng($"{KitDir}/aging_albedo.png");
            ApplyOverExisting();
            foreach (var name in new[] { "walnut", "brass", "clear_glass", "aging", "bulb", "symbol_star", "book_red" })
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

        /// <summary>
        /// Clear glass: the table's alpha is the coverage of its diffuse part only. URP's "preserve specular" blending
        /// keeps the highlight at full strength, so a low alpha reads as clear glass with a highlight, not as a milky veil.
        /// </summary>
        [Test]
        public void Apply_Transparent_TakesItsAlphaFromTheTable_AndKeepsItsHighlight()
        {
            WriteTable(Row("clear_glass", transparent: true, alpha: 0.12f));
            ApplyOverExisting();
            var mat = AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/clear_glass.mat");
            Assert.AreEqual(0.12f, mat.GetColor("_BaseColor").a, 1e-4f);
            Assert.AreEqual(1f, mat.GetFloat("_BlendModePreserveSpecular"));
            Assert.IsTrue(mat.IsKeywordEnabled("_ALPHAPREMULTIPLY_ON"), "the highlight is not scaled by alpha");
        }

        [Test]
        public void Apply_Transparent_WithoutAnAlpha_Throws()
        {
            WriteTable(Row("clear_glass", transparent: true).Replace(",\"alpha\":0.2", ""));
            Assert.Throws<System.InvalidOperationException>(() => MaterialKit.Apply(TablePath, KitDir, MatDir));
        }

        /// <summary>
        /// An entry marked "decal" (grime, wear, stains laid over a surface): the baked albedo's alpha is its coverage,
        /// its smoothness is the table's, and all of its shading (highlight included) fades with the coverage, so a
        /// decal's transparent margin leaves the surface under it untouched.
        /// </summary>
        [Test]
        public void Apply_Decal_TakesCoverageFromItsAlbedoAlpha()
        {
            WriteTable(Row("aging", maps: true, transparent: true, alpha: 1f, decal: true));
            WritePng($"{KitDir}/aging_albedo.png");
            ApplyOverExisting();
            var mat = AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/aging.mat");
            Assert.IsNotNull(mat.GetTexture("_BaseMap"));
            Assert.AreEqual(new Color(1f, 1f, 1f, 1f), mat.GetColor("_BaseColor"));
            Assert.AreEqual(0.55f, mat.GetFloat("_Smoothness"), 1e-4f, "the albedo's alpha is coverage, not smoothness");
            Assert.IsFalse(mat.IsKeywordEnabled("_SMOOTHNESS_TEXTURE_ALBEDO_CHANNEL_A"));
            Assert.AreEqual(0f, mat.GetFloat("_BlendModePreserveSpecular"));
            Assert.IsFalse(mat.IsKeywordEnabled("_ALPHAPREMULTIPLY_ON"), "a decal's highlight fades with its coverage");
            Assert.IsNull(mat.GetTexture("_BumpMap"), "a decal without a baked normal keeps the surface's own");
        }

        /// <summary>A transparent textured entry is a decal only when the table says so: without the mark (a frosted or
        /// painted glass to come) it is glass and keeps its highlight.</summary>
        [Test]
        public void Apply_TransparentWithMaps_WithoutTheDecalMark_IsGlass()
        {
            WriteTable(Row("frosted", maps: true, transparent: true, alpha: 0.3f));
            WritePng($"{KitDir}/frosted_albedo.png");
            ApplyOverExisting();
            var mat = AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/frosted.mat");
            Assert.AreEqual(1f, mat.GetFloat("_BlendModePreserveSpecular"));
            Assert.IsTrue(mat.IsKeywordEnabled("_ALPHAPREMULTIPLY_ON"), "glass keeps its highlight");
        }

        /// <summary>Decals draw before the room's glass. Both are transparent, sorted back to front by their bounds'
        /// centres, and a wall-sized decal's centre can be nearer the camera than a jar or a pane in front of it: drawn
        /// after the glass (which writes no depth), the decal would paint over it.</summary>
        [Test]
        public void Apply_Decal_DrawsBeforeGlass()
        {
            WriteTable(Row("aging", maps: true, transparent: true, alpha: 1f, decal: true), Row("clear_glass", transparent: true));
            WritePng($"{KitDir}/aging_albedo.png");
            ApplyOverExisting();
            var decal = AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/aging.mat");
            var glass = AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/clear_glass.mat");
            UrpValidate(decal);
            Assert.Less(decal.renderQueue, glass.renderQueue);
            Assert.Greater(decal.renderQueue, (int)UnityEngine.Rendering.RenderQueue.GeometryLast, "still drawn as a transparent");
        }

        [TestCase(false, true)]
        [TestCase(true, false)]
        public void Apply_Decal_MustBeTransparentAndBaked(bool maps, bool transparent)
        {
            WriteTable(Row("aging", maps: maps, transparent: transparent, alpha: 1f, decal: true));
            Assert.Throws<System.InvalidOperationException>(() => MaterialKit.Apply(TablePath, KitDir, MatDir));
        }

        /// <summary>The table is checked whole before any material is written: a bad entry leaves every .mat as it was,
        /// not half the kit rewritten.</summary>
        [Test]
        public void Apply_InvalidTable_WritesNothing()
        {
            WriteTable(Row("cream"));
            MaterialKit.Apply(TablePath, KitDir, MatDir);
            WriteTable(Row("cream").Replace("[0.5,0.5,0.5]", "[0.9,0.1,0.1]"),
                Row("clear_glass", transparent: true).Replace(",\"alpha\":0.2", ""));
            Assert.Throws<System.InvalidOperationException>(() => MaterialKit.Apply(TablePath, KitDir, MatDir));
            Assert.AreEqual(0.5f, AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/cream.mat").GetColor("_BaseColor").r, 1e-4f,
                "cream, before the bad entry, was not rewritten");
            Assert.IsNull(AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/clear_glass.mat"));
        }

        /// <summary>Write reads three colour and three emission channels from every row. A row without them (or with fewer)
        /// is a table error, found with the rest before any material is written, not an exception halfway through the
        /// kit (R38).</summary>
        [TestCase("\"color\":[0.5,0.5,0.5],", "")]
        [TestCase("\"color\":[0.5,0.5,0.5]", "\"color\":[0.5,0.5]")]
        [TestCase("\"emission\":[0,0,0],", "")]
        [TestCase("\"emission\":[0,0,0]", "\"emission\":[0,0]")]
        public void Apply_RowWithoutThreeChannels_WritesNothing(string field, string replacement)
        {
            WriteTable(Row("cream"));
            MaterialKit.Apply(TablePath, KitDir, MatDir);
            WriteTable(Row("cream").Replace("[0.5,0.5,0.5]", "[0.9,0.1,0.1]"), Row("walnut").Replace(field, replacement));
            Assert.Throws<System.InvalidOperationException>(() => MaterialKit.Apply(TablePath, KitDir, MatDir));
            Assert.AreEqual(0.5f, AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/cream.mat").GetColor("_BaseColor").r, 1e-4f,
                "cream, before the bad row, was not rewritten");
            Assert.IsNull(AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/walnut.mat"));
        }

        /// <summary>
        /// An entry marked "dust_film" (the gear jar's old glass) draws with Workshop/DustyGlass: URP Lit's forward pass,
        /// its film thickening toward grazing angles. It is written like any glass (URP Lit's properties, the table's
        /// alpha, the highlight at full strength, the transparent queue); a material written as Lit before is switched
        /// over, and glass without the mark stays Lit.
        /// </summary>
        [Test]
        public void Apply_DustFilm_DrawsWithTheDustyGlassShader()
        {
            WriteTable(Row("sooty_glass", transparent: true, alpha: 0.25f));
            MaterialKit.Apply(TablePath, KitDir, MatDir);
            WriteTable(Row("sooty_glass", transparent: true, alpha: 0.25f, dustFilm: true), Row("clear_glass", transparent: true));
            ApplyOverExisting();
            var mat = AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/sooty_glass.mat");
            Assert.AreEqual("Workshop/DustyGlass", mat.shader.name);
            Assert.AreEqual(0.25f, mat.GetColor("_BaseColor").a, 1e-4f);
            Assert.IsTrue(mat.IsKeywordEnabled("_ALPHAPREMULTIPLY_ON"), "the highlight is not scaled by alpha");
            Assert.IsTrue(mat.IsKeywordEnabled("_SURFACE_TYPE_TRANSPARENT"));
            Assert.GreaterOrEqual(mat.renderQueue, (int)UnityEngine.Rendering.RenderQueue.Transparent);
            Assert.AreEqual("Universal Render Pipeline/Lit",
                AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/clear_glass.mat").shader.name);
        }

        /// <summary>A dust film lies on glass: an opaque entry or a decal marked "dust_film" is a table error.</summary>
        [TestCase(false, false)]
        [TestCase(true, true)]
        public void Apply_DustFilm_IsOnGlassOnly(bool transparent, bool decal)
        {
            WriteTable(Row("film", maps: decal, transparent: transparent, alpha: 0.25f, decal: decal, dustFilm: true));
            Assert.Throws<System.InvalidOperationException>(() => MaterialKit.Apply(TablePath, KitDir, MatDir));
        }

        /// <summary>The dust film's shader compiles for this editor's graphics API, without errors.</summary>
        [Test]
        public void DustyGlassShader_Compiles()
        {
            var shader = Shader.Find("Workshop/DustyGlass");
            Assert.IsNotNull(shader);
            Assert.IsFalse(ShaderUtil.ShaderHasError(shader),
                string.Join("; ", ShaderUtil.GetShaderMessages(shader).Select(m => m.message)));
            Assert.IsTrue(shader.isSupported);
        }

        /// <summary>A surface that gives light (bulb, lantern glass, the dawn glow) takes no shadows: the light sits
        /// in or behind it, and a shadow on a glow reads as a dark shape on the light itself.</summary>
        [Test]
        public void Apply_EmissiveMaterials_ReceiveNoShadows()
        {
            WriteTable(Row("cream"), Row("bulb").Replace("\"emission\":[0,0,0]", "\"emission\":[1.5,0.9,0.4]"));
            ApplyOverExisting();
            var bulb = AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/bulb.mat");
            var cream = AssetDatabase.LoadAssetAtPath<Material>($"{MatDir}/cream.mat");
            Assert.IsTrue(bulb.IsKeywordEnabled("_RECEIVE_SHADOWS_OFF"));
            Assert.AreEqual(0f, bulb.GetFloat("_ReceiveShadows"));
            Assert.IsFalse(cream.IsKeywordEnabled("_RECEIVE_SHADOWS_OFF"));
        }

        /// <summary>
        /// The dawn glow (window board gaps) and the doorway's daylight (the open doorway) are light only: a black base
        /// colour, so room lights and their shadows add nothing to them (the sconce threw the door keep's shadow across
        /// the doorway), and an emission below 1 in every channel, so the tonemapped glow keeps its tint instead of
        /// clipping.
        /// </summary>
        [TestCase("dawn_glow")]
        [TestCase("dawn_doorway")]
        public void Table_DawnGlow_IsEmissionOnly_AndBelowClipping(string name)
        {
            var glow = MaterialKit.Load()[name];
            Assert.AreEqual(new[] { 0f, 0f, 0f }, glow.color);
            Assert.IsTrue(glow.emission.All(c => c > 0f && c < 1f), string.Join(", ", glow.emission));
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
