using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;
using Workshop.Interaction;

namespace Workshop.Tests
{
    public class FlagMotionTests : SessionFixture
    {
        FlagMotion Drawer()
        {
            var motion = Spawn<FlagMotion>("DrawerMotion");
            motion.flag = "p2_drawer";
            motion.target = motion.transform;
            motion.openOffset = new Vector3(0, 0, 0.3f);
            motion.openEuler = new Vector3(0, 90, 0);
            return motion;
        }

        [UnityTest]
        public IEnumerator FlagAlreadySet_SnapsOpenOnLoad()
        {
            Session.State.SetFlag("p2_drawer");
            var drawer = Drawer();
            yield return null;

            Assert.AreEqual(0.3f, drawer.transform.localPosition.z, 1e-4f);
            Assert.AreEqual(90f, drawer.transform.localEulerAngles.y, 1e-3f);
        }

        [UnityTest]
        public IEnumerator FlagSet_AnimatesOpenOverDuration()
        {
            var drawer = Drawer();
            yield return null;
            Assert.AreEqual(0f, drawer.transform.localPosition.z, 1e-4f);

            Session.State.SetFlag("p2_drawer");
            yield return null;
            Assert.That(drawer.transform.localPosition.z, Is.LessThan(0.3f));

            yield return new WaitForSeconds(drawer.duration + 0.1f);
            Assert.AreEqual(0.3f, drawer.transform.localPosition.z, 1e-4f);
        }

        [UnityTest]
        public IEnumerator OtherFlag_DoesNothing()
        {
            var drawer = Drawer();
            yield return null;

            Session.State.SetFlag("p1_books");
            yield return new WaitForSeconds(0.1f);

            Assert.AreEqual(0f, drawer.transform.localPosition.z, 1e-4f);
        }
    }
}
