using UnityEngine;
using static Workshop.EditorTools.ArtKit;

namespace Workshop.EditorTools
{
    /// <summary>
    /// Placeholder art for room 01, built from primitives. Each method draws one prop in its own local frame:
    /// +X is the viewer's right, +Y up, and -Z points out of the wall toward the viewer.
    /// Parts that move or are clicked carry the names listed in Assets/Game/Art/README.md.
    /// </summary>
    public sealed class RoomArt
    {
        public readonly Material Floor, Wall, Ceiling, Wood, DarkWood, Brass, Iron, Paper, Cream, Glass, DawnGlow,
            BookRed, BookBlue, BookGreen, BookBlack, Canvas, Lens, ClockFace, Bulb, Cloth, LanternGlass;
        readonly Material[] fillerBooks;
        readonly ArtKit kit;

        public RoomArt(ArtKit kit)
        {
            this.kit = kit;
            Floor = kit.Mat("floor", Color.white, 0.35f, texture: "planks", tiling: new Vector2(2, 2));
            Wall = kit.Mat("wallpaper", Color.white, 0.08f, texture: "wallpaper", tiling: new Vector2(5, 2.5f));
            Ceiling = kit.Mat("ceiling", new Color(0.16f, 0.14f, 0.12f), 0.05f);
            Wood = kit.Mat("walnut", Color.white, 0.4f, texture: "wood", tiling: new Vector2(2, 1));
            DarkWood = kit.Mat("dark_walnut", new Color(0.45f, 0.4f, 0.38f), 0.45f, texture: "wood");
            // Low metallic: the room has no reflections to show, and fully metallic brass renders near-black.
            Brass = kit.Mat("brass", new Color(0.72f, 0.56f, 0.3f), 0.55f, 0.35f);
            Iron = kit.Mat("iron", new Color(0.2f, 0.2f, 0.21f), 0.4f, 0.3f);
            Paper = kit.Mat("paper", Color.white, 0.1f, texture: "paper");
            Cream = kit.Mat("cream", new Color(0.86f, 0.81f, 0.7f), 0.15f);
            Glass = kit.Mat("dark_glass", new Color(0.1f, 0.12f, 0.12f), 0.92f, 0.2f);
            DawnGlow = kit.Mat("dawn_glow", new Color(0.6f, 0.7f, 0.85f), 0f, emission: new Color(1.4f, 1.6f, 2.0f));
            BookRed = kit.Mat("book_red", new Color(0.52f, 0.12f, 0.1f), 0.3f);
            BookBlue = kit.Mat("book_blue", new Color(0.12f, 0.2f, 0.42f), 0.3f);
            BookGreen = kit.Mat("book_green", new Color(0.14f, 0.32f, 0.17f), 0.3f);
            BookBlack = kit.Mat("book_black", new Color(0.05f, 0.05f, 0.06f), 0.35f);
            Canvas = kit.Mat("painting", Color.white, 0.12f, texture: "painting");
            Lens = kit.Mat("painting_lens", Color.white, 0.6f, texture: "painting_lens", cutout: true);
            ClockFace = kit.Mat("clock_face", Color.white, 0.25f, texture: "clock_face");
            Bulb = kit.Mat("bulb", new Color(1f, 0.85f, 0.6f), 0.5f, emission: new Color(1.5f, 0.95f, 0.45f));
            Cloth = kit.Mat("coat", new Color(0.2f, 0.19f, 0.15f), 0.08f);
            LanternGlass = kit.Mat("lantern_glass", new Color(0.9f, 0.7f, 0.45f), 0.8f, emission: new Color(0.9f, 0.55f, 0.22f));
            fillerBooks = new[]
            {
                kit.Mat("book_umber", new Color(0.33f, 0.22f, 0.14f), 0.3f),
                kit.Mat("book_ochre", new Color(0.55f, 0.42f, 0.22f), 0.3f),
                kit.Mat("book_plum", new Color(0.26f, 0.18f, 0.24f), 0.3f),
                kit.Mat("book_slate", new Color(0.26f, 0.28f, 0.3f), 0.3f),
                kit.Mat("book_moss", new Color(0.3f, 0.32f, 0.2f), 0.3f),
                kit.Mat("book_sand", new Color(0.62f, 0.56f, 0.44f), 0.3f),
            };
        }

        public Material Emblem(string kind) =>
            kit.Mat("emblem_" + kind, Color.white, 0.5f, 0.6f, texture: "emblem_" + kind, cutout: true);

        public Material Symbol(string kind) =>
            kit.Mat("symbol_" + kind, new Color(0.85f, 0.7f, 0.42f), 0.5f, 0.5f, texture: "symbol_" + kind, cutout: true,
                emission: Color.black);

        // ---------- room shell ----------

        public void Shell(Transform root)
        {
            Box(root, "Floor", new Vector3(0, -0.05f, 0), new Vector3(6, 0.1f, 6), Floor);
            Box(root, "Ceiling", new Vector3(0, 3.05f, 0), new Vector3(6, 0.1f, 6), Ceiling);
            WallSide(root, "North", new Vector3(0, 0, 3f), 0);
            WallSide(root, "East", new Vector3(3f, 0, 0), 90);
            WallSide(root, "South", new Vector3(0, 0, -3f), 180);
            WallSide(root, "West", new Vector3(-3f, 0, 0), 270);
            for (int i = -2; i <= 2; i++)
                Box(root, "Beam" + i, new Vector3(i * 1.3f, 2.9f, 0), new Vector3(0.16f, 0.2f, 6), DarkWood);
        }

        void WallSide(Transform root, string name, Vector3 position, float yaw)
        {
            var side = Empty(root, name, position, new Vector3(0, yaw, 0)).transform;
            Box(side, "Paper", new Vector3(0, 1.5f, 0.05f), new Vector3(6.2f, 3f, 0.1f), Wall);
            Box(side, "Wainscot", new Vector3(0, 0.45f, -0.02f), new Vector3(6f, 0.9f, 0.04f), Wood);
            Box(side, "ChairRail", new Vector3(0, 0.92f, -0.04f), new Vector3(6f, 0.05f, 0.06f), DarkWood);
            Box(side, "Skirting", new Vector3(0, 0.06f, -0.05f), new Vector3(6f, 0.12f, 0.03f), DarkWood);
            Box(side, "Crown", new Vector3(0, 2.96f, -0.04f), new Vector3(6f, 0.08f, 0.08f), DarkWood);
        }

        // ---------- north wall ----------

        public void Door(Transform root)
        {
            Box(root, "JambL", new Vector3(-0.56f, 1.08f, -0.03f), new Vector3(0.1f, 2.16f, 0.1f), DarkWood);
            Box(root, "JambR", new Vector3(0.56f, 1.08f, -0.03f), new Vector3(0.1f, 2.16f, 0.1f), DarkWood);
            Box(root, "Lintel", new Vector3(0, 2.2f, -0.03f), new Vector3(1.22f, 0.12f, 0.1f), DarkWood);
            Decal(root, "Doorway", new Vector3(0, 1.05f, -0.005f), new Vector2(1.02f, 2.1f), DawnGlow);

            var door = Empty(root, "Door", new Vector3(-0.5f, 0, -0.04f)).transform;
            Box(door, "Leaf", new Vector3(0.5f, 1.05f, 0), new Vector3(1.0f, 2.1f, 0.05f), Wood);
            for (int row = 0; row < 3; row++)
                Box(door, "Panel" + row, new Vector3(0.5f, 0.45f + row * 0.62f, -0.03f), new Vector3(0.74f, 0.48f, 0.015f), DarkWood);
            Ball(door, "Knob", new Vector3(0.88f, 1.0f, -0.07f), 0.07f, Brass);
            Box(door, "Escutcheon", new Vector3(0.88f, 0.9f, -0.03f), new Vector3(0.06f, 0.14f, 0.012f), Brass);
            Box(door, "Keyhole", new Vector3(0.88f, 0.88f, -0.037f), new Vector3(0.014f, 0.04f, 0.004f), Iron);
        }

        public void WallClock(Transform root)
        {
            // Hollow case: the crank waits inside the pendulum cabinet.
            Box(root, "Back", new Vector3(0, 1.62f, -0.01f), new Vector3(0.6f, 1.24f, 0.02f), DarkWood);
            Box(root, "SideL", new Vector3(-0.29f, 1.62f, -0.12f), new Vector3(0.04f, 1.24f, 0.22f), Wood);
            Box(root, "SideR", new Vector3(0.29f, 1.62f, -0.12f), new Vector3(0.04f, 1.24f, 0.22f), Wood);
            Box(root, "Crest", new Vector3(0, 2.27f, -0.12f), new Vector3(0.7f, 0.08f, 0.26f), Wood);
            Box(root, "Base", new Vector3(0, 0.98f, -0.12f), new Vector3(0.66f, 0.06f, 0.26f), Wood);
            Box(root, "FaceBoard", new Vector3(0, 1.97f, -0.22f), new Vector3(0.56f, 0.56f, 0.02f), Wood);
            Box(root, "Shelf", new Vector3(0, 1.67f, -0.12f), new Vector3(0.54f, 0.03f, 0.2f), Wood);
            Decal(root, "Face", new Vector3(0, 1.97f, -0.232f), new Vector2(0.48f, 0.48f), ClockFace);
            Cyl(root, "Pin", new Vector3(0, 1.97f, -0.25f), 0.03f, 0.02f, Brass, new Vector3(90, 0, 0));

            var hour = Empty(root, "HourHand", new Vector3(0, 1.97f, -0.248f)).transform;
            Box(hour, "Blade", new Vector3(0, 0.06f, 0), new Vector3(0.024f, 0.13f, 0.006f), Iron);
            var minute = Empty(root, "MinuteHand", new Vector3(0, 1.97f, -0.242f)).transform;
            Box(minute, "Blade", new Vector3(0, 0.09f, 0), new Vector3(0.014f, 0.2f, 0.006f), Iron);

            Cyl(root, "Rod", new Vector3(0, 1.38f, -0.1f), 0.012f, 0.5f, Brass);
            Cyl(root, "Bob", new Vector3(0, 1.12f, -0.1f), 0.14f, 0.015f, Brass, new Vector3(90, 0, 0));

            var door = Empty(root, "PendulumDoor", new Vector3(-0.27f, 0, -0.235f)).transform;
            Box(door, "Frame", new Vector3(0.27f, 1.32f, 0), new Vector3(0.54f, 0.62f, 0.02f), Wood);
            Box(door, "Pane", new Vector3(0.27f, 1.32f, -0.012f), new Vector3(0.4f, 0.48f, 0.006f), Glass);
            Ball(door, "Pull", new Vector3(0.48f, 1.32f, -0.03f), 0.03f, Brass);
        }

        public void Coat(Transform root)
        {
            Box(root, "Rail", new Vector3(0, 1.75f, -0.02f), new Vector3(0.5f, 0.06f, 0.03f), DarkWood);
            Cyl(root, "Peg", new Vector3(0, 1.75f, -0.07f), 0.03f, 0.09f, Brass, new Vector3(90, 0, 0));
            // A work coat hung by its collar: narrow shoulders, sleeves falling straight, a flared hem.
            Box(root, "Collar", new Vector3(0, 1.69f, -0.09f), new Vector3(0.14f, 0.07f, 0.06f), Cloth, new Vector3(-10, 0, 0));
            Box(root, "ShoulderL", new Vector3(-0.1f, 1.62f, -0.1f), new Vector3(0.2f, 0.06f, 0.09f), Cloth, new Vector3(0, 0, 18));
            Box(root, "ShoulderR", new Vector3(0.1f, 1.62f, -0.1f), new Vector3(0.2f, 0.06f, 0.09f), Cloth, new Vector3(0, 0, -18));
            Box(root, "Chest", new Vector3(0, 1.36f, -0.1f), new Vector3(0.34f, 0.48f, 0.07f), Cloth);
            Box(root, "Hem", new Vector3(0, 0.98f, -0.1f), new Vector3(0.4f, 0.3f, 0.06f), Cloth, new Vector3(0, 0, 1.5f));
            Box(root, "SleeveL", new Vector3(-0.2f, 1.3f, -0.11f), new Vector3(0.09f, 0.58f, 0.08f), Cloth, new Vector3(0, 0, -5));
            Box(root, "SleeveR", new Vector3(0.2f, 1.3f, -0.11f), new Vector3(0.09f, 0.58f, 0.08f), Cloth, new Vector3(0, 0, 4));
            Box(root, "Placket", new Vector3(0.02f, 1.2f, -0.138f), new Vector3(0.012f, 0.72f, 0.004f), DarkWood);
            Box(root, "Pocket", new Vector3(0.09f, 1.04f, -0.134f), new Vector3(0.12f, 0.12f, 0.008f), Cloth);
            Box(root, "Rag", new Vector3(0.09f, 1.1f, -0.14f), new Vector3(0.05f, 0.06f, 0.01f), Cream, new Vector3(0, 0, 12));
        }

        public void Sconce(Transform root)
        {
            Box(root, "Plate", new Vector3(0, 0, -0.01f), new Vector3(0.1f, 0.18f, 0.02f), Brass);
            Cyl(root, "Arm", new Vector3(0, 0.02f, -0.08f), 0.02f, 0.14f, Brass, new Vector3(90, 0, 0));
            Cyl(root, "Cup", new Vector3(0, 0.04f, -0.15f), 0.08f, 0.04f, Brass);
            Cyl(root, "Shade", new Vector3(0, 0.12f, -0.15f), 0.11f, 0.07f, DarkWood);
            NoShadow(Ball(root, "Bulb", new Vector3(0, 0.08f, -0.15f), 0.05f, Bulb));
        }

        // ---------- east wall ----------

        public static readonly string[] BookOrderOnShelf = { "tree", "sun", "moon", "wave" };

        public void Bookshelf(Transform root)
        {
            const float w = 2f, h = 2.2f, d = 0.38f;
            Box(root, "Back", new Vector3(0, h / 2, -0.01f), new Vector3(w, h, 0.02f), DarkWood);
            Box(root, "SideL", new Vector3(-w / 2, h / 2, -d / 2), new Vector3(0.04f, h, d), Wood);
            Box(root, "SideR", new Vector3(w / 2, h / 2, -d / 2), new Vector3(0.04f, h, d), Wood);
            Box(root, "Top", new Vector3(0, h, -d / 2), new Vector3(w + 0.08f, 0.04f, d + 0.04f), Wood);
            float[] boards = { 0.08f, 0.55f, 1.0f, 1.45f, 1.9f };
            for (int i = 0; i < boards.Length; i++)
                Box(root, "Board" + i, new Vector3(0, boards[i], -d / 2), new Vector3(w - 0.04f, 0.03f, d), Wood);

            var random = new System.Random(7);
            for (int row = 2; row < boards.Length; row++)
                FillRow(root, random, boards[row] + 0.015f, row == 2, to: row == 3 ? 0.5f : 0.95f); // gap for the gear jar

            // Bottom row: the right half hides a compartment behind a sliding panel.
            FillRow(root, random, boards[0] + 0.015f, false, -0.95f, -0.05f);
            var panel = Empty(root, "Panel", new Vector3(0.47f, 0.31f, -0.34f)).transform;
            Box(panel, "Board", Vector3.zero, new Vector3(0.9f, 0.44f, 0.02f), Wood);
            Box(panel, "Seam", new Vector3(0, 0.12f, -0.012f), new Vector3(0.86f, 0.008f, 0.004f), DarkWood);
            Box(root, "CompartmentFloor", new Vector3(0.47f, 0.1f, -0.18f), new Vector3(0.9f, 0.01f, 0.3f), DarkWood);

            FillRow(root, random, boards[1] + 0.015f, false);
        }

        void FillRow(Transform root, System.Random random, float y, bool withColoredBooks, float from = -0.95f, float to = 0.95f)
        {
            float x = from;
            int colored = 0;
            int index = 0;
            float[] colouredSlots = { -0.62f, -0.18f, 0.24f, 0.66f };
            while (x < to - 0.04f)
            {
                if (withColoredBooks && colored < 4 && x >= colouredSlots[colored])
                {
                    string kind = BookOrderOnShelf[colored];
                    // The four clue books stand slightly proud of the row, worn from use.
                    var book = Empty(root, "Book_" + kind, new Vector3(x + 0.03f, y, -0.225f)).transform;
                    Box(book, "Cover", new Vector3(0, 0.17f, 0), new Vector3(0.055f, 0.34f, 0.26f), BookMat(kind));
                    Decal(book, "Emblem", new Vector3(0, 0.22f, -0.131f), new Vector2(0.05f, 0.05f), Emblem(kind));
                    Box(book, "BandTop", new Vector3(0, 0.3f, -0.131f), new Vector3(0.056f, 0.008f, 0.002f), Brass);
                    x += 0.065f;
                    colored++;
                    continue;
                }
                float width = 0.025f + (float)random.NextDouble() * 0.035f;
                float height = 0.24f + (float)random.NextDouble() * 0.1f;
                float lean = random.NextDouble() < 0.08 ? 6f : 0f;
                Box(root, $"Filler_{y:0.00}_{index++}", new Vector3(x + width / 2, y + height / 2, -0.2f),
                    new Vector3(width, height, 0.22f + (float)random.NextDouble() * 0.04f),
                    fillerBooks[random.Next(fillerBooks.Length)], new Vector3(0, 0, lean));
                x += width + 0.004f;
                if (random.NextDouble() < 0.06) x += 0.08f;
            }
        }

        Material BookMat(string kind) => kind switch
        {
            "sun" => BookRed,
            "wave" => BookBlue,
            "tree" => BookGreen,
            _ => BookBlack,
        };

        public void GearJar(Transform root)
        {
            Cyl(root, "Jar", new Vector3(0, 0.1f, 0), 0.14f, 0.2f, Glass);
            Cyl(root, "Lid", new Vector3(0, 0.205f, 0), 0.15f, 0.02f, Brass);
            Box(root, "Label", new Vector3(0, 0.1f, -0.071f), new Vector3(0.08f, 0.05f, 0.002f), Paper);
            for (int i = 0; i < 4; i++)
                Cyl(root, "Gear" + i, new Vector3(-0.04f + i * 0.025f, 0.05f + i * 0.03f, -0.02f), 0.05f + i * 0.01f, 0.008f,
                    Brass, new Vector3(80, i * 30, 0));
        }

        // ---------- south wall ----------

        public void Workbench(Transform root)
        {
            Box(root, "Top", new Vector3(0, 0.9f, -0.38f), new Vector3(2.0f, 0.06f, 0.76f), Wood);
            foreach (float x in new[] { -0.94f, 0.94f })
            foreach (float z in new[] { -0.1f, -0.7f })
                Box(root, $"Leg_{x}_{z}", new Vector3(x, 0.44f, z), new Vector3(0.07f, 0.88f, 0.07f), DarkWood);
            Box(root, "Stretcher", new Vector3(0, 0.15f, -0.1f), new Vector3(1.8f, 0.05f, 0.04f), DarkWood);
            Box(root, "Apron", new Vector3(-0.45f, 0.8f, -0.76f), new Vector3(1.0f, 0.14f, 0.02f), DarkWood);
            Box(root, "ApronR", new Vector3(0.89f, 0.8f, -0.76f), new Vector3(0.12f, 0.14f, 0.02f), DarkWood);

            var drawer = Empty(root, "Drawer", new Vector3(0.45f, 0.8f, -0.5f)).transform;
            Box(drawer, "Front", new Vector3(0, 0, -0.26f), new Vector3(0.66f, 0.14f, 0.02f), Wood);
            Box(drawer, "Bottom", new Vector3(0, -0.06f, 0), new Vector3(0.6f, 0.01f, 0.5f), DarkWood);
            Box(drawer, "SideL", new Vector3(-0.3f, -0.01f, 0), new Vector3(0.01f, 0.1f, 0.5f), DarkWood);
            Box(drawer, "SideR", new Vector3(0.3f, -0.01f, 0), new Vector3(0.01f, 0.1f, 0.5f), DarkWood);
            Box(drawer, "BackPanel", new Vector3(0, -0.01f, 0.25f), new Vector3(0.6f, 0.1f, 0.01f), DarkWood);
            Ball(drawer, "Pull", new Vector3(0, 0.0f, -0.29f), 0.035f, Brass);
            Box(drawer, "LockPlate", new Vector3(0, 0.045f, -0.272f), new Vector3(0.04f, 0.03f, 0.004f), Brass);

            // Pegboard of tools above the bench.
            Box(root, "Pegboard", new Vector3(0, 1.55f, -0.015f), new Vector3(1.6f, 0.7f, 0.03f), DarkWood);
            for (int i = 0; i < 7; i++)
            {
                float x = -0.65f + i * 0.21f;
                Cyl(root, "Peg" + i, new Vector3(x, 1.75f, -0.05f), 0.012f, 0.06f, Brass, new Vector3(90, 0, 0));
                Box(root, "Tool" + i, new Vector3(x, 1.6f - (i % 3) * 0.04f, -0.045f),
                    new Vector3(0.025f + (i % 2) * 0.02f, 0.2f + (i % 3) * 0.06f, 0.015f), i % 2 == 0 ? Iron : Wood);
            }
        }

        public void PocketWatch(Transform root)
        {
            Cyl(root, "Case", new Vector3(0, 0.008f, 0), 0.09f, 0.016f, Brass);
            Cyl(root, "Dial", new Vector3(0, 0.017f, 0), 0.075f, 0.002f, Cream);
            Cyl(root, "Lid", new Vector3(0, 0.05f, 0.05f), 0.09f, 0.006f, Brass, new Vector3(-70, 0, 0));
            Box(root, "Movement", new Vector3(0.09f, 0.006f, 0.01f), new Vector3(0.05f, 0.012f, 0.05f), Brass, new Vector3(0, 25, 0));
            Box(root, "Tweezers", new Vector3(-0.1f, 0.003f, -0.02f), new Vector3(0.01f, 0.004f, 0.12f), Iron, new Vector3(0, -30, 0));
        }

        public void DeskLamp(Transform root)
        {
            Cyl(root, "Base", new Vector3(0, 0.01f, 0), 0.16f, 0.02f, Iron);
            Cyl(root, "Post", new Vector3(0, 0.2f, 0), 0.02f, 0.38f, Brass);
            Cyl(root, "Arm", new Vector3(0, 0.42f, -0.1f), 0.02f, 0.26f, Brass, new Vector3(70, 0, 0));
            Cyl(root, "Shade", new Vector3(0, 0.44f, -0.24f), 0.16f, 0.1f, Iron, new Vector3(-25, 0, 0));
            NoShadow(Ball(root, "Bulb", new Vector3(0, 0.4f, -0.25f), 0.06f, Bulb));
        }

        /// <summary>Symbols on the lid, in <see cref="Workshop.Puzzles.Symbols.All"/> order, named Lamp0..Lamp3.</summary>
        public void MusicBox(Transform root)
        {
            Box(root, "Body", new Vector3(0, 0.05f, 0), new Vector3(0.26f, 0.1f, 0.17f), Wood);
            Box(root, "Lid", new Vector3(0, 0.11f, 0), new Vector3(0.27f, 0.02f, 0.18f), DarkWood);
            Box(root, "Inlay", new Vector3(0, 0.1205f, 0), new Vector3(0.23f, 0.002f, 0.12f), Brass);
            string[] kinds = { "star", "circle", "triangle", "square" };
            for (int i = 0; i < 4; i++)
                Decal(root, "Lamp" + i, new Vector3(-0.084f + i * 0.056f, 0.123f, 0), new Vector2(0.045f, 0.045f),
                    Symbol(kinds[i]), new Vector3(90, 0, 0));
            Cyl(root, "Socket", new Vector3(0.131f, 0.05f, 0), 0.024f, 0.01f, Iron, new Vector3(0, 0, 90));
            var crank = Empty(root, "Crank", new Vector3(0.14f, 0.05f, 0)).transform;
            Cyl(crank, "Shaft", new Vector3(0.02f, 0, 0), 0.012f, 0.04f, Brass, new Vector3(0, 0, 90));
            Box(crank, "Arm", new Vector3(0.04f, 0.025f, 0), new Vector3(0.008f, 0.06f, 0.012f), Brass);
            Ball(crank, "Knob", new Vector3(0.05f, 0.055f, 0), 0.02f, Wood);
        }

        // ---------- west wall ----------

        public void Painting(Transform root)
        {
            Box(root, "Frame", new Vector3(0, 0, -0.02f), new Vector3(1.06f, 0.78f, 0.04f), Brass);
            Box(root, "Liner", new Vector3(0, 0, -0.035f), new Vector3(0.98f, 0.7f, 0.02f), DarkWood);
            var canvas = Decal(root, "Canvas", new Vector3(0, 0, -0.047f), new Vector2(0.96f, 0.675f), Canvas);
            canvas.AddComponent<BoxCollider>().size = new Vector3(1f, 1f, 0.01f);
            var lens = Empty(root, "Lens", new Vector3(0.39f, -0.27f, -0.06f)).transform;
            Decal(lens, "Glass", Vector3.zero, new Vector2(0.17f, 0.17f), Lens);
            Cyl(lens, "Rim", new Vector3(0, 0, 0.004f), 0.18f, 0.006f, Brass, new Vector3(90, 0, 0));
        }

        /// <summary>Hollow iron safe. The door (named Door) carries Dial0..Dial3 and Handle.</summary>
        public void Safe(Transform root)
        {
            const float w = 0.62f, h = 0.72f, d = 0.56f;
            Box(root, "Back", new Vector3(0, h / 2, -0.02f), new Vector3(w, h, 0.04f), Iron);
            Box(root, "SideL", new Vector3(-w / 2 + 0.02f, h / 2, -d / 2), new Vector3(0.04f, h, d), Iron);
            Box(root, "SideR", new Vector3(w / 2 - 0.02f, h / 2, -d / 2), new Vector3(0.04f, h, d), Iron);
            Box(root, "Top", new Vector3(0, h - 0.02f, -d / 2), new Vector3(w, 0.04f, d), Iron);
            Box(root, "Bottom", new Vector3(0, 0.02f, -d / 2), new Vector3(w, 0.04f, d), Iron);
            Box(root, "Inside", new Vector3(0, h / 2, -0.045f), new Vector3(w - 0.08f, h - 0.08f, 0.005f), DarkWood);

            var door = Empty(root, "Door", new Vector3(-w / 2, 0, -d - 0.01f)).transform;
            Box(door, "Plate", new Vector3(w / 2, h / 2, 0), new Vector3(w, h, 0.04f), Iron);
            Box(door, "Trim", new Vector3(w / 2, h / 2, -0.021f), new Vector3(w - 0.08f, h - 0.08f, 0.004f), Brass);
            Box(door, "Inset", new Vector3(w / 2, h / 2, -0.024f), new Vector3(w - 0.1f, h - 0.1f, 0.004f), Iron);
            string[] kinds = { "star", "circle", "triangle", "square" };
            for (int i = 0; i < 4; i++)
            {
                var dial = Empty(door, "Dial" + i, new Vector3(w / 2 - 0.165f + i * 0.11f, 0.47f, -0.07f)).transform;
                Box(dial, "Drum", Vector3.zero, Vector3.one * 0.085f, Brass);
                for (int k = 0; k < 4; k++)
                {
                    var faceRotation = Quaternion.Inverse(Quaternion.Euler(k * 90f, 0, 0));
                    var face = Decal(dial, "Face" + k, faceRotation * new Vector3(0, 0, -0.0435f),
                        new Vector2(0.065f, 0.065f), SymbolDark(kinds[k]));
                    face.transform.localRotation = faceRotation;
                }
            }
            var handle = Empty(door, "Handle", new Vector3(w / 2, 0.24f, -0.06f)).transform;
            Cyl(handle, "Hub", Vector3.zero, 0.07f, 0.04f, Brass, new Vector3(90, 0, 0));
            Box(handle, "Bar", new Vector3(0, 0, -0.02f), new Vector3(0.22f, 0.025f, 0.025f), Brass);
        }

        Material SymbolDark(string kind) =>
            kit.Mat("symbol_engraved_" + kind, new Color(0.12f, 0.1f, 0.08f), 0.3f, 0.2f, texture: "symbol_" + kind, cutout: true);

        public void Window(Transform root)
        {
            Box(root, "Frame", new Vector3(0, 0, -0.02f), new Vector3(0.9f, 1.1f, 0.06f), DarkWood);
            Decal(root, "Light", new Vector3(0, 0, -0.051f), new Vector2(0.78f, 0.98f), DawnGlow);
            Box(root, "Mullion", new Vector3(0, 0, -0.06f), new Vector3(0.03f, 0.98f, 0.02f), DarkWood);
            float[] boards = { 0.36f, 0.12f, -0.14f, -0.36f };
            for (int i = 0; i < boards.Length; i++)
                Box(root, "Board" + i, new Vector3(0, boards[i], -0.085f), new Vector3(0.96f, 0.18f, 0.025f), Wood,
                    new Vector3(0, 0, i % 2 == 0 ? 3f : -2f));
            Box(root, "Sill", new Vector3(0, -0.57f, -0.07f), new Vector3(1.0f, 0.04f, 0.14f), DarkWood);
        }

        public void Lantern(Transform root)
        {
            Box(root, "Base", new Vector3(0, 0.015f, 0), new Vector3(0.16f, 0.03f, 0.16f), Iron);
            foreach (float x in new[] { -0.07f, 0.07f })
            foreach (float z in new[] { -0.07f, 0.07f })
                Box(root, $"Post_{x}_{z}", new Vector3(x, 0.14f, z), new Vector3(0.012f, 0.22f, 0.012f), Iron);
            NoShadow(Cyl(root, "Glass", new Vector3(0, 0.14f, 0), 0.12f, 0.2f, LanternGlass));
            Box(root, "Cap", new Vector3(0, 0.26f, 0), new Vector3(0.17f, 0.03f, 0.17f), Iron);
            Cyl(root, "Ring", new Vector3(0, 0.31f, 0), 0.07f, 0.008f, Iron, new Vector3(90, 0, 0));
        }

        /// <summary>Light-emitting parts sit around their light source and must not shadow it.</summary>
        static GameObject NoShadow(GameObject go)
        {
            go.GetComponent<Renderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            return go;
        }

        // ---------- pickups ----------

        public void Note(Transform root)
        {
            Decal(root, "Sheet", new Vector3(0, 0.002f, 0), new Vector2(0.16f, 0.12f), Paper, new Vector3(90, 0, 0));
            Box(root, "Hit", new Vector3(0, 0.005f, 0), new Vector3(0.16f, 0.01f, 0.12f), Paper)
                .GetComponent<Renderer>().enabled = false;
        }

        public void SmallKey(Transform root)
        {
            Cyl(root, "Bow", new Vector3(-0.03f, 0.004f, 0), 0.03f, 0.006f, Brass);
            Box(root, "Shank", new Vector3(0.01f, 0.004f, 0), new Vector3(0.06f, 0.006f, 0.008f), Brass);
            Box(root, "Bit", new Vector3(0.035f, 0.004f, 0.008f), new Vector3(0.01f, 0.006f, 0.014f), Brass);
        }

        public void Magnifier(Transform root)
        {
            Cyl(root, "Rim", new Vector3(0, 0.008f, 0), 0.08f, 0.012f, Brass);
            Cyl(root, "Lens", new Vector3(0, 0.0085f, 0), 0.068f, 0.013f, Glass);
            Box(root, "Handle", new Vector3(0.09f, 0.008f, 0), new Vector3(0.1f, 0.014f, 0.018f), DarkWood);
        }

        public void Crank(Transform root)
        {
            Cyl(root, "Shaft", new Vector3(0, 0, 0), 0.012f, 0.05f, Brass, new Vector3(0, 0, 90));
            Box(root, "Arm", new Vector3(0.025f, 0.025f, 0), new Vector3(0.008f, 0.06f, 0.012f), Brass);
            Ball(root, "Knob", new Vector3(0.025f, 0.055f, 0), 0.022f, Wood);
        }

        public void DoorKey(Transform root)
        {
            Cyl(root, "Bow", new Vector3(-0.06f, 0.006f, 0), 0.05f, 0.01f, Iron);
            Box(root, "Shank", new Vector3(0.02f, 0.006f, 0), new Vector3(0.12f, 0.01f, 0.012f), Iron);
            Box(root, "Bit", new Vector3(0.07f, 0.006f, 0.014f), new Vector3(0.02f, 0.01f, 0.024f), Iron);
        }
    }
}
