using System.Diagnostics;
using System.IO;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace LocalDictation.App.Services;

internal static class PalaBridgePreferences
{
    public static string ReadName(string legacyName, string? profile = null) =>
        ReadField(profile, "note-bridge-preferences.json", "name") ?? legacyName;

    public static string? ReadAddress(string? profile = null)
    {
        var id = ReadField(profile, "config.json", "discovery_id");
        return id != null && Regex.IsMatch(id, "^pala-[0-9a-f]{24}$")
            ? $"https://{id}.local:8443" : null;
    }

    static string? ReadField(string? profile, string file, string field)
    {
        try
        {
            using var stream = File.Open(Path.Combine(profile ?? PalaBridgeInstallation.Profile, file),
                FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
            using var document = JsonDocument.Parse(stream);
            return document.RootElement.ValueKind == JsonValueKind.Object &&
                document.RootElement.TryGetProperty(field, out var value) &&
                value.ValueKind == JsonValueKind.String && !string.IsNullOrWhiteSpace(value.GetString())
                ? value.GetString() : null;
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or JsonException)
        {
            return null;
        }
    }

    public static async Task<string> SaveName(string name)
    {
        var start = PalaBridgeInstallation.ManagedStart("bridge_preferences.py", false)
            ?? throw new IOException("The local Bridge runtime is unavailable.");
        start.RedirectStandardOutput = true;
        start.RedirectStandardError = true;
        start.StandardOutputEncoding = Encoding.UTF8;
        start.StandardInputEncoding = Encoding.UTF8;
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(20));
        using var process = Process.Start(start) ?? throw new IOException("The Bridge name could not be saved.");
        try
        {
            var output = process.StandardOutput.ReadToEndAsync(timeout.Token);
            var errors = process.StandardError.ReadToEndAsync(timeout.Token);
            await process.StandardInput.WriteAsync(JsonSerializer.Serialize(new { name }).AsMemory(), timeout.Token);
            process.StandardInput.Close();
            await process.WaitForExitAsync(timeout.Token);
            using var reply = JsonDocument.Parse(await output);
            await errors;
            if (process.ExitCode != 0 || !reply.RootElement.TryGetProperty("ok", out var ok) || !ok.GetBoolean())
            {
                var message = reply.RootElement.TryGetProperty("error", out var failure) &&
                    failure.ValueKind == JsonValueKind.String ? failure.GetString() : null;
                throw new IOException(message ?? "The Bridge name could not be saved.");
            }
            return reply.RootElement.GetProperty("bridge").GetProperty("name").GetString()
                ?? throw new IOException("Bridge returned no saved name.");
        }
        catch (OperationCanceledException)
        {
            throw new IOException("Saving the Bridge name timed out. Try again.");
        }
        finally
        {
            if (!process.HasExited)
            {
                try { process.Kill(entireProcessTree: true); }
                catch (InvalidOperationException) when (process.HasExited) { }
                await process.WaitForExitAsync();
            }
        }
    }
}
