using System.IO;
using System.Reflection;
using LocalDictation.App;
using LocalDictation.Core;

static class ReviewStorageStatusChecks
{
    const BindingFlags Instance = BindingFlags.NonPublic | BindingFlags.Instance;
    const string AudioError = "The recording could not be saved.";

    public static void Run(string output, List<string> checks)
    {
        var dir = TestStores.Create(output, "review-storage-status");
        var blocked = Path.Combine(dir, "blocked");
        File.WriteAllText(blocked, "Synthetic path with no room for a Review directory.");
        foreach (var (hasText, writable) in new[] { (true, true), (true, false), (false, false) })
        {
            var document = new ReviewDocument();
            if (hasText) document.SetPrimary("Synthetic text available to copy.");
            var controller = ReviewWorkflowChecks.Controller(output, document);
            typeof(AppController).GetField("<History>k__BackingField", Instance)!.SetValue(controller, Array.Empty<HistoryEntry>());
            var folder = writable ? Path.Combine(dir, "pending") : blocked;
            var pending = new PendingReviews(new ReviewStore(folder));
            typeof(AppController).GetField("pending", Instance)!.SetValue(controller, pending);
            typeof(AppController).GetMethod("SaveReviewAfterAudioFailure", Instance)!.Invoke(controller, [document, AudioError]);
            if (!hasText)
                Require(controller.ConnectionMessage == AudioError && pending.Documents.Count == 0,
                    "Failed audio-only recording claimed text had been saved.");
            else if (writable)
                Require(controller.ConnectionMessage.Contains("saved in Review") &&
                    new ReviewStore(folder).Load().Single().OutputText == document.OutputText,
                    "Review storage was not verified before claiming that the text was saved.");
            else
                Require(controller.ConnectionMessage.Contains("only in memory") &&
                    controller.ConnectionMessage.Contains("Copy it before exiting") &&
                    pending.UnsavedIds.Contains(document.Id) && pending.Documents.Single().OutputText == document.OutputText,
                    "A failed audio and Review save did not keep the text and explain recovery.");
        }
        checks.Add("audio failure distinguishes saved, unsaved and absent Review text");

        var confirmation = typeof(AppController).GetMethod("ExitConfirmation", BindingFlags.NonPublic | BindingFlags.Static)!;
        string? Exit(bool importing = false, bool recording = false, bool privateText = false,
            bool reading = false, bool unsaved = false) =>
            (string?)confirmation.Invoke(null, [importing, recording, privateText, reading, unsaved]);
        Require(Exit() is null && Exit(recording: true)!.Contains("try to save") &&
            Exit(importing: true)!.Contains("waiting will be skipped") &&
            Exit(reading: true)!.Contains("Read aloud will stop") &&
            Exit(importing: true, privateText: true, unsaved: true) is { } combined &&
            combined.Contains("Saved results stay in History") && combined.Contains("private dictation text will be discarded") &&
            combined.Contains("save it from the Read aloud player"),
            "Exit confirmation does not match the activities it will interrupt.");
        checks.Add("activity-specific Exit consequences and private text");
    }

    static void Require(bool value, string message)
    {
        if (!value) throw new InvalidOperationException(message);
    }
}
