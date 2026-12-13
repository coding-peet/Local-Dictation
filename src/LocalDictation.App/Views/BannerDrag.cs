using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Media;
using LocalDictation.App.Services;
using LocalDictation.Core;

namespace LocalDictation.App.Views;

/// <summary>Moves a focus-neutral banner in screen pixels and keeps its last in-session position.</summary>
internal sealed class BannerDrag(Window window, Func<nint> anchor)
{
    PixelBounds? manualPosition;
    PixelBounds dragBounds;
    BannerMonitor.Point dragStart;
    bool positioning, dragging, moved;

    nint Handle => new WindowInteropHelper(window).Handle;

    public void Attach(FrameworkElement grip, string tooltip, Action? click = null)
    {
        grip.Cursor = Cursors.SizeAll;
        grip.ToolTip = tooltip;
        if (grip is Panel panel) panel.Background = Brushes.Transparent;
        grip.MouseLeftButtonDown += (_, args) =>
        {
            var bounds = BannerMonitor.Bounds(Handle);
            if (bounds is null || !BannerMonitor.GetCursorPos(out dragStart)) return;
            dragBounds = bounds.Value;
            moved = false;
            dragging = grip.CaptureMouse();
            args.Handled = dragging;
        };
        grip.MouseMove += (_, args) =>
        {
            if (!dragging || args.LeftButton != MouseButtonState.Pressed || !BannerMonitor.GetCursorPos(out var pointer)) return;
            var x = pointer.X - dragStart.X;
            var y = pointer.Y - dragStart.Y;
            if (Math.Abs(x) + Math.Abs(y) < 4) return;
            moved = true;
            var handle = Handle;
            BannerMonitor.Move(handle, dragBounds.Left + x, dragBounds.Top + y);
            manualPosition = BannerMonitor.Bounds(handle);
            args.Handled = true;
        };
        grip.MouseLeftButtonUp += (_, args) =>
        {
            if (!dragging) return;
            dragging = false;
            grip.ReleaseMouseCapture();
            Position();
            args.Handled = true;
            if (!moved) click?.Invoke();
        };
        grip.LostMouseCapture += (_, _) =>
        {
            if (!dragging) return;
            dragging = false;
            Position();
        };
    }

    public void Position()
    {
        if (positioning || dragging) return;
        positioning = true;
        try
        {
            var result = BannerMonitor.Position(Handle, anchor(), window.Width, window.Height, manualPosition);
            if (manualPosition is not null && result is not null) manualPosition = result;
        }
        finally { positioning = false; }
    }
}
