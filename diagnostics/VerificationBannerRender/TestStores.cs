using System.IO;

// Each process runs a single windowless suite. Only generated stores go here.
// Keep screenshots, measurements, and results.json directly in the output.
internal static class TestStores
{
    private static readonly List<DirectoryInfo> owned = [];

    public static string Create(string output, string purpose)
    {
        if (purpose != Path.GetFileName(purpose) || string.IsNullOrWhiteSpace(purpose))
            throw new ArgumentException("Expected a fixture name.", nameof(purpose));
        var dir = new DirectoryInfo(Path.Combine(output, $"{purpose}-{Guid.NewGuid():N}"));
        CheckParents(dir.Parent);
        if (Path.Exists(dir.FullName)) throw new IOException("Fixture path already exists.");
        dir.Create();
        owned.Add(dir);
        return dir.FullName;
    }

    private static void CheckParents(DirectoryInfo? dir)
    {
        for (; dir != null; dir = dir.Parent)
        {
            dir.Refresh();
            if ((dir.Attributes & FileAttributes.ReparsePoint) != 0)
                throw new IOException($"Refusing to follow a link at {dir.FullName}");
        }
    }

    public static void RemoveAfterSuccess()
    {
        foreach (var dir in owned)
        {
            CheckParents(dir);
            // Reject links before descending. Never enumerate other runs.
            var pending = new Stack<DirectoryInfo>();
            pending.Push(dir);
            while (pending.TryPop(out var folder))
            {
                foreach (var item in folder.EnumerateFileSystemInfos())
                {
                    if ((item.Attributes & FileAttributes.ReparsePoint) != 0)
                        throw new IOException($"Unexpected link in test data: {item.FullName}");
                    if (item is DirectoryInfo child) pending.Push(child);
                }
            }
            dir.Delete(recursive: true);
        }
        owned.Clear();
    }
}
