namespace LocalDictation.Core;

public sealed record SpeechPreferences(string Model, string Language, string Voice, double Speed)
{
    public static SpeechPreferences Default { get; } = new("piper-lili", "sk", "lili", 1);

    public const string AutoLanguage = "auto";

    public static string[] AutoCandidates(IEnumerable<string> supported, IReadOnlyList<string> preferred) =>
        preferred.Count == 0 ? supported.ToArray() : preferred.Where(supported.Contains).ToArray();

    public void Validate()
    {
        if (!ValidId(Model) || !ValidId(Language) || !ValidId(Voice) ||
            !double.IsFinite(Speed) || Speed is < 0.7 or > 1.5)
            throw new ArgumentException("Choose a valid speech model, language, voice and speed.");
    }

    static bool ValidId(string? value) => value is { Length: >= 1 and <= 48 } &&
        value.All(character => char.IsAsciiLetterOrDigit(character) || character is '-' or '_');
}

public sealed record SpeechVoiceInfo(string Id, string Name);

public sealed record SpeechModelInfo
{
    public string Id { get; init; } = "";
    public string Name { get; init; } = "";
    public string[] Languages { get; init; } = [];
    public SpeechVoiceInfo[] Voices { get; init; } = [];
    public bool Installed { get; init; }
    public bool CanInstall { get; init; }
    public bool CanRemove { get; init; }
    public long DownloadBytes { get; init; }
}
