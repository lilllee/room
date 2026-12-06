namespace Workshop.EditorTools
{
    /// <summary>Regenerates everything derived from source: text tables, content, rendering, audio, scenes, icons, title.</summary>
    public static class Pipeline
    {
        public static void BuildAll()
        {
            LocalizationImporter.Import();
            ContentBuilder.Build();
            RenderSetup.Apply();
            AudioBuilder.Build();
            RoomBuilder.Build();
            IconBuilder.Build();
            TitleBuilder.Build();
        }
    }
}
