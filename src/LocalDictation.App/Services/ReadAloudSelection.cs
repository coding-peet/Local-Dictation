using System.Windows.Automation;
using LocalDictation.Core;

namespace LocalDictation.App.Services;

internal static class ReadAloudSelection
{
    public static string? Capture(nint window, CancellationToken token)
    {
        token.ThrowIfCancellationRequested();
        if (window == 0 || WindowsTextDelivery.ForegroundWindow != window) return null;
        var focused = AutomationElement.FocusedElement;
        if (focused is null || focused.Current.IsPassword || !focused.Current.IsEnabled) return null;
        var scope = AutomationWindowScope.Resolve(focused, window, token);
        if (scope.Status != AutomationWindowScope.ScopeStatus.Matched) return null;

        return ReadFromProviders(() => ReadSelection(focused, token), ReadDocumentSelection, IsCurrent);

        bool IsCurrent()
        {
            token.ThrowIfCancellationRequested();
            return WindowsTextDelivery.ForegroundWindow == window &&
                AutomationWindowScope.IsCurrent(scope.NativeHost, window) &&
                focused.Equals(AutomationElement.FocusedElement);
        }

        string? ReadDocumentSelection()
        {
            // A focused control in a web view can have no selection even when the
            // enclosing document has one. Only consider its nearest document.
            var walker = new TreeWalker(new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Document));
            var document = walker.Normalize(focused);
            token.ThrowIfCancellationRequested();
            if (document is null || document.Equals(focused) || document.Current.ControlType != ControlType.Document ||
                document.Current.IsPassword || !document.Current.IsEnabled) return null;
            var documentScope = AutomationWindowScope.Resolve(document, window, token);
            if (documentScope.Status != AutomationWindowScope.ScopeStatus.Matched || !IsCurrent()) return null;
            var text = ReadSelection(document, token);
            return AutomationWindowScope.IsCurrent(documentScope.NativeHost, window) ? text : null;
        }
    }

    internal static string? ReadFromProviders(Func<string?> readFocused,
        Func<string?> readDocument, Func<bool> isCurrent)
    {
        var text = readFocused();
        if (string.IsNullOrEmpty(text))
        {
            if (!isCurrent()) return null;
            text = readDocument();
        }
        return text is not null && isCurrent() ? text : null;
    }

    static string? ReadSelection(AutomationElement element, CancellationToken token)
    {
        token.ThrowIfCancellationRequested();
        if (!element.TryGetCurrentPattern(TextPattern.Pattern, out var provider)) return null;
        var parts = new List<string>();
        var remaining = ReadAloudPlayback.MaxTextLength;
        foreach (var range in ((TextPattern)provider).GetSelection())
        {
            token.ThrowIfCancellationRequested();
            var text = range.GetText(ReadAloudPlayback.MaxTextLength + 1);
            if (string.IsNullOrEmpty(text)) continue;
            remaining -= text.Length + (parts.Count == 0 ? 0 : 1);
            if (remaining < 0)
                throw new SelectionTooLongException();
            parts.Add(text);
        }

        token.ThrowIfCancellationRequested();
        return parts.Count == 0 ? null : string.Join("\n", parts);
    }

    public sealed class SelectionTooLongException() : InvalidOperationException(
        $"Choose up to {ReadAloudPlayback.MaxTextLength} characters to read aloud.");
}
