namespace Workshop.EditorTools
{
    /// <summary>Regenerates everything derived from source: text tables, content, rendering, scenes, icons, title.</summary>
    public static class Pipeline
    {
        public static void BuildAll()
        {
            LocalizationImporter.Import();
            ContentBuilder.Build();
            RenderSetup.Apply();
            RoomBuilder.Build();
            IconBuilder.Build();
            TitleBuilder.Build();
        }
    }
}
