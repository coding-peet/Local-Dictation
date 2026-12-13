using System.ComponentModel;
using System.Security.Cryptography;
using System.Text.Json;

namespace LocalDictation.Core;

public sealed record ReadAloudHistoryEntry(Guid Id, DateTimeOffset SavedAt,
    SpeechPreferences Preferences, double DurationSeconds,
    [property: System.Text.Json.Serialization.JsonIgnore(Condition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)]
    string? Text = null);

/// <summary>Explicitly saved speech, protected for the current Windows account.</summary>
public sealed class ReadAloudHistoryStore(string directory)
{
    public List<string> Errors { get; } = [];

    public void Save(Guid id, SpeechPreferences preferences, byte[] wave, string? text = null)
    {
        var metadataPath = PathFor(id, ".speech");
        var audioPath = PathFor(id, ".audio");
        if (File.Exists(metadataPath) && File.Exists(audioPath)) return;

        preferences.Validate();
        var pcm = RecordedAudio.PcmFromWave(wave, ReadAloudPlayback.SampleRate);
        var duration = pcm.Length / (2.0 * ReadAloudPlayback.SampleRate);
        CryptographicOperations.ZeroMemory(pcm);
        var entry = new ReadAloudHistoryEntry(id, DateTimeOffset.Now, preferences, duration, text);
        var metadata = JsonSerializer.SerializeToUtf8Bytes(entry);
        try
        {
            AtomicFile.Write(audioPath, UserProtection.Transform(wave, false));
            try { AtomicFile.Write(metadataPath, UserProtection.Transform(metadata, false)); }
            catch { File.Delete(audioPath); throw; }
        }
        finally { CryptographicOperations.ZeroMemory(metadata); }
    }

    public IReadOnlyList<ReadAloudHistoryEntry> Load()
    {
        Errors.Clear();
        if (!Directory.Exists(directory)) return [];
        var entries = new List<ReadAloudHistoryEntry>();
        foreach (var path in Directory.EnumerateFiles(directory, "*.speech"))
        {
            try
            {
                var metadata = UserProtection.Transform(File.ReadAllBytes(path), true);
                try
                {
                    var entry = JsonSerializer.Deserialize<ReadAloudHistoryEntry>(metadata);
                    if (entry is null || entry.Preferences is null || entry.DurationSeconds <= 0 ||
                        path != PathFor(entry.Id, ".speech"))
                        throw new InvalidDataException();
                    entry.Preferences.Validate();
                    entries.Add(entry);
                }
                finally { CryptographicOperations.ZeroMemory(metadata); }
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or Win32Exception
                or InvalidDataException or JsonException or ArgumentException)
            {
                Errors.Add(Path.GetFileName(path));
            }
        }
        return entries.OrderByDescending(entry => entry.SavedAt).ToArray();
    }

    public void Delete(Guid id)
    {
        File.Delete(PathFor(id, ".audio"));
        File.Delete(PathFor(id, ".speech"));
    }

    public byte[] ReadAudio(Guid id) =>
        UserProtection.Transform(File.ReadAllBytes(PathFor(id, ".audio")), true);

    string PathFor(Guid id, string extension) => Path.Combine(directory, id.ToString("N") + extension);
}
