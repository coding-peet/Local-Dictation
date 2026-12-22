using System.Diagnostics;
using System.IO;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace LocalDictation.App.Services;

internal static class PalaBridgePreferences
{
    public sealed record Bridge(string Name, string WeatherLocation, string HolidayCountry);
    public sealed record Processing(string Mode, string TaskList, string CalendarId,
        bool TasksLoginConfigured, bool CalendarLoginConfigured, bool WorkspaceLoginConfigured);
    public sealed record Snapshot(Bridge? Bridge, Processing? Processing, string? WorkspaceStatus);
    public sealed record SignInCheck(string Status, bool? Verified);

    static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);

    public static Task<Snapshot> Read() => Run<Snapshot>(new { op = "get" });
    public static Task<Snapshot> SaveBridge(Dictionary<string, string> changes) => Run<Snapshot>(new { op = "bridge.save", changes });
    public static Task<Snapshot> SaveProcessing(string mode, string taskList, string calendarId) =>
        Run<Snapshot>(new { op = "bridge.processing.save", mode, taskList, calendarId });
    public static Task<SignInCheck> CheckCodex() =>
        Run<SignInCheck>(new { op = "bridge.processing.codex.check" }, TimeSpan.FromSeconds(30));
    public static Task<Snapshot> SignInToGoogle(string provider) =>
        Run<Snapshot>(new { op = "bridge.processing.google.login", provider },
            TimeSpan.FromMinutes(provider == "workspace" ? 6 : 5));
    public static Task<SignInCheck> CheckGoogleSignIn(string provider) =>
        Run<SignInCheck>(new { op = "bridge.processing.google.check", provider }, TimeSpan.FromSeconds(40));

    public static Task<SignInCheck> CheckWorkspaceSignIn() =>
        Run<SignInCheck>(new { op = "bridge.workspace.check" }, TimeSpan.FromSeconds(150));

    public sealed record GoogleReconnect(bool Tasks, bool Calendar, bool Workspace);

    public static GoogleReconnect ReadGoogleReconnect(string? profile = null)
    {
        // Only Bridge can determine whether a saved grant was rejected. Reading
        // its local markers neither opens credentials nor starts a network check.
        var root = profile ?? PalaBridgeInstallation.Profile;
        return new(File.Exists(Path.Combine(root, "google-tasks-reconnect.required")),
                   File.Exists(Path.Combine(root, "google-calendar-reconnect.required")),
                   File.Exists(Path.Combine(root, "google-workspace-reconnect.required")));
    }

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

    static async Task<T> Run<T>(object request, TimeSpan? wait = null)
    {
        var start = PalaBridgeInstallation.ManagedStart("bridge_preferences.py", false)
            ?? throw new IOException("The local Bridge runtime is unavailable.");
        start.RedirectStandardOutput = true;
        start.RedirectStandardError = true;
        start.StandardOutputEncoding = Encoding.UTF8;
        start.StandardInputEncoding = Encoding.UTF8;
        using var timeout = new CancellationTokenSource(wait ?? TimeSpan.FromSeconds(20));
        using var process = Process.Start(start) ?? throw new IOException("The Bridge settings could not be accessed.");
        try
        {
            var output = process.StandardOutput.ReadToEndAsync(timeout.Token);
            var errors = process.StandardError.ReadToEndAsync(timeout.Token);
            await process.StandardInput.WriteAsync(JsonSerializer.Serialize(request, JsonOptions).AsMemory(), timeout.Token);
            process.StandardInput.Close();
            await process.WaitForExitAsync(timeout.Token);
            using var reply = JsonDocument.Parse(await output);
            await errors;
            if (process.ExitCode != 0 || !reply.RootElement.TryGetProperty("ok", out var ok) || !ok.GetBoolean())
            {
                var message = reply.RootElement.TryGetProperty("error", out var failure) &&
                    failure.ValueKind == JsonValueKind.String ? failure.GetString() : null;
                throw new IOException(message ?? "The Bridge settings could not be accessed.");
            }
            return reply.RootElement.Deserialize<T>(JsonOptions)
                ?? throw new IOException("Bridge returned no settings response.");
        }
        catch (OperationCanceledException)
        {
            throw new IOException("The Bridge settings request timed out. Try again.");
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
