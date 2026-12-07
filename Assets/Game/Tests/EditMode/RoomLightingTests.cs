using System.Linq;
using NUnit.Framework;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Workshop.EditorTools;

namespace Workshop.Tests
{
    /// <summary>Lights of the generated room scene (Room01) and the shadow settings they render with.</summary>
    public class RoomLightingTests
    {
        [SetUp]
        public void OpenRoom() => EditorSceneManager.OpenScene(RoomBuilder.DefaultScenePath);

        [TearDown]
        public void CloseRoom() => EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

        static Transform Named(string name) =>
            Object.FindObjectsByType<Transform>(FindObjectsInactive.Include, FindObjectsSortMode.None).First(t => t.name == name);

        /// <summary>
        /// The desk lamp's spot shines out of its shade: desk_lamp.py points the shade 35° forward of straight down
        /// (its AIM). The pocket watch, the music box and note3 (shown once the box plays) sit well inside the cone.
        /// </summary>
        [Test]
        public void DeskLamp_ShinesAlongItsShade_OntoTheWorkArea()
        {
            var spot = Named("DeskLamp").GetComponent<Light>();
            var lamp = spot.transform.parent;
            Assert.AreEqual("desk_lamp", lamp.name, "the spot hangs from the lamp");
            float aim = 35f * Mathf.Deg2Rad;
            var shadeAxis = lamp.TransformDirection(new Vector3(0, -Mathf.Cos(aim), -Mathf.Sin(aim)));
            Assert.Less(Vector3.Angle(spot.transform.forward, shadeAxis), 2f, "the spot shines along the shade's axis");

            foreach (var id in new[] { "pocket_watch", "music_box", "note3" })
            {
                var toItem = Named(id).position - spot.transform.position;
                Assert.Less(Vector3.Angle(spot.transform.forward, toItem), spot.spotAngle / 2 - 8f, $"{id} sits well inside the cone");
                Assert.Less(toItem.magnitude, spot.range / 2, $"{id} is well within the lamp's range");
            }
        }

        /// <summary>
        /// The Sconce lights the clock face at a grazing angle from 1.3 m to its left, where even a full-resolution
        /// shadow-map texel smears across centimetres of dial: the hands' shadow and the dial-hole rim's crescent came
        /// out stair-stepped. The hands cast no shadow and the dial (the 7:40 clue) takes none; URP Lit reads that from
        /// the material (clock_face's receive_shadows_off in materials.json), not from the renderer's flag.
        /// </summary>
        [Test]
        public void ClockDial_TakesNoShadows()
        {
            var clock = Object.FindFirstObjectByType<Workshop.Puzzles.DialPuzzle>();
            var dial = clock.GetComponentsInChildren<Renderer>().Single(r => r.name == "dial");
            Assert.IsTrue(dial.sharedMaterial.IsKeywordEnabled("_RECEIVE_SHADOWS_OFF"), $"the dial's {dial.sharedMaterial.name} receives no shadows");
            foreach (var hand in new[] { clock.hourHand, clock.minuteHand })
            foreach (var r in hand.GetComponentsInChildren<Renderer>())
                Assert.AreEqual(UnityEngine.Rendering.ShadowCastingMode.Off, r.shadowCastingMode, $"{hand.name}/{r.name} casts no shadow");
        }

        /// <summary>
        /// Every shadow-casting point and spot light gets its shadow maps at the High tier resolution (the default tier
        /// of a light). When they do not all fit the additional-light atlas, URP halves every one of them, and thin casters
        /// close to their receivers (the clock hands, the dial's bezel) throw stair-stepped shadows.
        /// </summary>
        [Test]
        public void AdditionalLightShadows_FitTheAtlasAtFullResolution()
        {
            var pipeline = new SerializedObject(AssetDatabase.LoadMainAssetAtPath(RenderSetup.PipelinePath));
            long atlas = pipeline.FindProperty("m_AdditionalLightsShadowmapResolution").intValue;
            long slice = pipeline.FindProperty("m_AdditionalLightsShadowResolutionTierHigh").intValue;
            var casters = Object.FindObjectsByType<Light>(FindObjectsSortMode.None)
                .Where(l => l.shadows != LightShadows.None && (l.type == LightType.Point || l.type == LightType.Spot)).ToArray();
            long maps = casters.Sum(l => l.type == LightType.Point ? 6 : 1);

            Assert.LessOrEqual(maps * slice * slice, atlas * atlas,
                $"{maps} shadow maps of {slice}² from {string.Join(", ", casters.Select(l => l.name))} must fit a {atlas}² atlas");
            Assert.AreEqual(3, pipeline.FindProperty("m_SoftShadowQuality").intValue, "soft shadows filter at High");
        }

        /// <summary>
        /// The Sconce reaches across the room, so the far (south) wall keeps some of its warm light (05f80bc took its range
        /// from 5 m, where the far wall got none). But at 8 m it also lit the far corners, and their grime read cleaner than
        /// before the aging (look-fix1 F4). URP fades a point light to nothing at its range: (1 - (d/range)^4)^2 of the
        /// inverse square. The far wall's middle, at the sconce's height, keeps at least 15 % of it; the far corners
        /// (the room's walls at ±2.95 m) at most 10 %.
        /// </summary>
        [Test]
        public void Sconce_ReachesTheFarWall_NotItsCorners()
        {
            var sconce = Named("Sconce").GetComponent<Light>();
            Vector3 at = sconce.transform.position;
            float Fade(Vector3 p)
            {
                float k = (p - at).sqrMagnitude / (sconce.range * sconce.range);
                return Mathf.Pow(Mathf.Clamp01(1f - k * k), 2f);
            }
            var farMiddle = new Vector3(0, at.y, -2.95f);
            Assert.GreaterOrEqual(Fade(farMiddle), 0.15f, $"the far wall's middle, {(farMiddle - at).magnitude:F2} m off, keeps the sconce's light");
            foreach (float x in new[] { -2.95f, 2.95f })
            {
                var corner = new Vector3(x, at.y, -2.95f);
                Assert.LessOrEqual(Fade(corner), 0.1f, $"the far corner at x {x}, {(corner - at).magnitude:F2} m off, is past most of its light");
            }
        }

        /// <summary>
        /// One reflection probe gives the room's glossy surfaces, the glass above all, the room to reflect: without it
        /// URP glass showed only the lights' highlights. RoomBuilder bakes it once (not realtime) into a cubemap asset,
        /// small (128 px) and no brighter than what it captured, box-projected over the room's interior so a reflection
        /// sits on the wall it comes from. A probe is not a light (spec §5.4).
        /// </summary>
        [Test]
        public void ReflectionProbe_IsBaked_AndBoxProjectedOverTheRoom()
        {
            var probes = Object.FindObjectsByType<ReflectionProbe>(FindObjectsSortMode.None);
            Assert.AreEqual(1, probes.Length, "one reflection probe");
            var probe = probes[0];
            Assert.AreNotEqual(UnityEngine.Rendering.ReflectionProbeMode.Realtime, probe.mode, "baked, not realtime");
            Assert.IsNotNull(probe.texture, "its baked cubemap is assigned");
            Assert.AreEqual(UnityEngine.Rendering.TextureDimension.Cube, probe.texture.dimension);
            Assert.IsTrue(AssetDatabase.Contains(probe.texture), "the cubemap is an asset next to the scene");
            Assert.AreEqual(128, probe.resolution);
            Assert.LessOrEqual(probe.intensity, 1f);

            Assert.IsTrue(probe.boxProjection, "box projection");
            var pipeline = new SerializedObject(AssetDatabase.LoadMainAssetAtPath(RenderSetup.PipelinePath));
            Assert.IsTrue(pipeline.FindProperty("m_ReflectionProbeBoxProjection").boolValue, "URP projects probes onto their box");
            // The interior: walls at ±2.95 m, floor to ceiling 3 m (room_shell.py IN, CEILING).
            var interior = new Bounds(new Vector3(0, 1.5f, 0), new Vector3(5.9f, 3f, 5.9f));
            Assert.That(Vector3.Distance(probe.bounds.min, interior.min), Is.LessThan(0.05f), $"box {probe.bounds} spans the room {interior}");
            Assert.That(Vector3.Distance(probe.bounds.max, interior.max), Is.LessThan(0.05f), $"box {probe.bounds} spans the room {interior}");
        }
    }
}
