using System.Globalization;
using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Interop;
using System.Windows.Media;
using LocalDictation.App.Services;
using LocalDictation.Core;
using MaterialDesignThemes.Wpf;

namespace LocalDictation.App.Views;

/// <summary>Read-aloud player that leaves focus and the original text selection in place.</summary>
internal sealed class SpeechBannerWindow : Window
{
    readonly TextBlock details = Ui.Text("", 12);
    readonly TextBlock time = Ui.Text("00:00 / —", 12);
    readonly Slider timeline = new HistoryAudioPlayerControl.RecordingTimeline {
        Minimum = 0, Maximum = 1, SmallChange = 1, LargeChange = 5, IsMoveToPointEnabled = true
    };
    readonly PackIcon playbackIcon = new() { Kind = PackIconKind.Play, Width = 20, Height = 20 };
    readonly AudioWaveformView waveform = new();
    readonly Button playPause;
    readonly Button speedButton;
    readonly Dictionary<double, MenuItem> speedChoices = new();
    double displayedSpeed;
    readonly Button stop;
    readonly Button save;
    readonly Button saveHistory;
    readonly BannerDrag drag;
    bool updatingTimeline, draggingTimeline;
    TimeSpan? total;
    public string? LanguageLabel { get; set; }
    nint origin;

    public SpeechBannerWindow(Action stopReading, Action saveAudio, Action archiveAudio, Action dismiss, Action togglePlayback, Action<TimeSpan> seek, Action<double> changeSpeed)
    {
        Title = "Local Dictation read aloud";
        Width = 480;
        Height = 128;
        WindowStyle = WindowStyle.None;
        ResizeMode = ResizeMode.NoResize;
        ShowActivated = false;
        ShowInTaskbar = false;
        Topmost = true;
        AllowsTransparency = true;
        Background = Brushes.Transparent;
        SetResourceReference(StyleProperty, "CloudBannerWindow");
        drag = new BannerDrag(this, () => origin);

        var cloud = Ui.BannerCloud();

        var badgeIcon = new PackIcon { Kind = PackIconKind.VolumeHigh, Width = 19, Height = 19 };
        badgeIcon.HorizontalAlignment = HorizontalAlignment.Center;
        badgeIcon.VerticalAlignment = VerticalAlignment.Center;
        badgeIcon.SetResourceReference(Control.ForegroundProperty, "OnAccent");
        var badge = new Border {
            Child = badgeIcon, Width = 36, Height = 36, CornerRadius = new(18),
            VerticalAlignment = VerticalAlignment.Center
        };
        badge.SetResourceReference(Border.BackgroundProperty, "Accent");

        var headline = Ui.Text("Read aloud", 14, true);
        headline.Margin = new(0, 0, 0, 2);
        headline.SetResourceReference(TextBlock.ForegroundProperty, "Accent");
        details.Margin = new(0);
        details.TextWrapping = TextWrapping.NoWrap;
        details.TextTrimming = TextTrimming.CharacterEllipsis;
        details.SetResourceReference(TextBlock.ForegroundProperty, "Muted");
        AutomationProperties.SetLiveSetting(details, AutomationLiveSetting.Polite);
        var copy = new StackPanel { Margin = new(10, 0, 6, 0), VerticalAlignment = VerticalAlignment.Center };
        copy.Children.Add(headline);
        copy.Children.Add(details);
        drag.Attach(badge, "Drag to move the read-aloud banner");
        drag.Attach(copy, "Drag to move the read-aloud banner");

        stop = Ui.IconButton(PackIconKind.Stop, "Stop reading", stopReading);
        save = Ui.IconButton(PackIconKind.ContentSaveOutline, "Save audio as WAV", saveAudio);
        save.SetResourceReference(Control.ForegroundProperty, "Accent");
        var close = Ui.IconButton(PackIconKind.Close, "Close read-aloud banner", dismiss);
        saveHistory = Ui.Button("Save to History", archiveAudio);
        saveHistory.SetResourceReference(Control.ForegroundProperty, "Accent");
        saveHistory.ToolTip = "Keep this text and audio in History → Read aloud";
        ToolTipService.SetShowOnDisabled(saveHistory, true);
        var buttons = Ui.Row(save, saveHistory, close);
        var header = new DockPanel { LastChildFill = true, Height = 46 };
        DockPanel.SetDock(badge, Dock.Left);
        DockPanel.SetDock(buttons, Dock.Right);
        header.Children.Add(badge);
        header.Children.Add(buttons);
        header.Children.Add(copy);

        playPause = Ui.IconButton(PackIconKind.Play, "Play audio", togglePlayback);
        playPause.Content = playbackIcon;
        playPause.SetResourceReference(Control.ForegroundProperty, "Accent");
        var speedMenu = new ContextMenu { Placement = PlacementMode.Bottom };
        speedMenu.SetResourceReference(BackgroundProperty, "SurfaceContainer");
        speedMenu.SetResourceReference(ForegroundProperty, "Ink");
        foreach (var value in new[] { 0.75, 1, 1.25, 1.5, 1.75, 2 })
        {
            var choice = new MenuItem { Header = SpeedLabel(value), IsCheckable = true };
            choice.Click += (_, _) =>
            {
                choice.IsChecked = displayedSpeed == value;
                changeSpeed(value);
            };
            speedChoices.Add(value, choice);
            speedMenu.Items.Add(choice);
        }
        speedButton = Ui.Button("1×", () => speedMenu.IsOpen = true);
        speedButton.MinWidth = speedButton.Width = 50;
        speedButton.Padding = new(0);
        speedButton.SetResourceReference(Control.ForegroundProperty, "Accent");
        speedButton.ContextMenu = speedMenu;
        speedMenu.PlacementTarget = speedButton;
        UpdatePlaybackSpeed(1);
        timeline.SetResourceReference(Control.ForegroundProperty, "Accent");
        timeline.Margin = new(2, 0, 6, 0);
        AutomationProperties.SetName(timeline, "Read-aloud playback position");
        AutomationProperties.SetHelpText(timeline, "Drag to seek when synthesis is complete.");
        timeline.ValueChanged += (_, _) =>
        {
            if (updatingTimeline || !timeline.IsEnabled) return;
            var position = TimeSpan.FromSeconds(timeline.Value);
            if (draggingTimeline) ShowTime(position);
            else seek(position);
        };
        timeline.AddHandler(Thumb.DragStartedEvent, new DragStartedEventHandler((_, _) => draggingTimeline = true));
        timeline.AddHandler(Thumb.DragCompletedEvent, new DragCompletedEventHandler((_, _) =>
        {
            draggingTimeline = false;
            if (timeline.IsEnabled) seek(TimeSpan.FromSeconds(timeline.Value));
        }));

        time.TextWrapping = TextWrapping.NoWrap;
        time.VerticalAlignment = VerticalAlignment.Center;
        time.Margin = new(4, 0, 10, 0);
        time.SetResourceReference(TextBlock.ForegroundProperty, "Muted");
        AutomationProperties.SetName(time, "Elapsed and total playback time");
        var player = new DockPanel { LastChildFill = true, Height = 48 };
        var transport = Ui.Row(stop, playPause, speedButton);
        DockPanel.SetDock(transport, Dock.Left);
        DockPanel.SetDock(time, Dock.Right);
        player.Children.Add(transport);
        player.Children.Add(time);
        player.Children.Add(HistoryAudioPlayerControl.TimelineWithWaveform(timeline, waveform, "Read-aloud energy waveform"));

        var content = new StackPanel();
        content.Children.Add(header);
        content.Children.Add(player);
        var outer = new Border {
            Child = content, Margin = new(12), Padding = new(12, 3, 6, 3),
            Background = Brushes.Transparent
        };
        var layers = new Grid { Background = Brushes.Transparent, ClipToBounds = true };
        layers.Children.Add(cloud);
        layers.Children.Add(outer);
        Content = layers;

        SourceInitialized += (_, _) =>
        {
            var handle = new WindowInteropHelper(this).Handle;
            SetWindowLongPtr(handle, -20, GetWindowLongPtr(handle, -20) | 0x08000080);
            HwndSource.FromHwnd(handle).AddHook((nint hwnd, int message, nint wp, nint lp, ref bool handled) =>
            {
                if (message == 0x21) { handled = true; return 3; }
                if (message == 0x2E0) Dispatcher.InvokeAsync(drag.Position);
                return 0;
            });
        };
        Loaded += (_, _) => drag.Position();
    }

    public void ShowState(ReadAloudState state, bool canSave, bool saved, bool historySaved, bool historySaving)
    {
        if (state == ReadAloudState.Idle)
        {
            if (IsVisible) Hide();
            return;
        }
        UpdateContent(state, canSave, saved, historySaved, historySaving);
        if (!IsVisible)
        {
            origin = WindowsTextDelivery.ForegroundWindow;
            Show();
            drag.Position();
        }
    }

    internal void UpdateContent(ReadAloudState state, bool canSave, bool saved, bool historySaved, bool historySaving)
    {
        var status = saved ? "WAV saved" : state switch
        {
            ReadAloudState.Preparing => "Preparing audio…",
            ReadAloudState.Playing when !canSave => "Playing · generating more",
            ReadAloudState.Playing => "Playing",
            ReadAloudState.Paused => "Paused",
            _ => "Finished · WAV ready"
        };
        details.Text = LanguageLabel is { } language ? $"{status} · {language}" : status;
        details.ToolTip = details.Text;
        var playing = state == ReadAloudState.Playing;
        playbackIcon.Kind = playing ? PackIconKind.Pause : PackIconKind.Play;
        var label = playing ? "Pause audio" : "Play audio";
        AutomationProperties.SetName(playPause, label);
        playPause.ToolTip = label;
        playPause.IsEnabled = state is ReadAloudState.Playing or ReadAloudState.Paused || canSave;
        speedButton.IsEnabled = playPause.IsEnabled;
        stop.IsEnabled = state is ReadAloudState.Preparing or ReadAloudState.Playing or ReadAloudState.Paused;
        save.IsEnabled = canSave;
        saveHistory.IsEnabled = canSave && !historySaved && !historySaving;
        var historyLabel = historySaved ? "Saved to History" : historySaving ? "Saving…" : "Save to History";
        saveHistory.Content = historyLabel;
        AutomationProperties.SetName(saveHistory, historyLabel);
    }

    static string SpeedLabel(double value) => value.ToString("0.##", CultureInfo.InvariantCulture) + "×";

    internal void UpdatePlaybackSpeed(double value)
    {
        if (displayedSpeed == value) return;
        displayedSpeed = value;
        var label = SpeedLabel(value);
        speedButton.Content = label;
        speedButton.ToolTip = "Playback speed";
        AutomationProperties.SetName(speedButton, $"Playback speed, {label}");
        foreach (var choice in speedChoices) choice.Value.IsChecked = choice.Key == value;
    }

    internal void UpdateTimeline(TimeSpan position, TimeSpan received, bool complete, IReadOnlyList<float> envelope)
    {
        waveform.Peaks = envelope;
        total = complete ? received : null;
        updatingTimeline = true;
        try
        {
            timeline.IsEnabled = complete;
            timeline.Maximum = Math.Max(received.TotalSeconds, 0.001);
            if (!draggingTimeline) timeline.Value = position.TotalSeconds;
            ShowTime(draggingTimeline ? TimeSpan.FromSeconds(timeline.Value) : position);
        }
        finally { updatingTimeline = false; }
    }

    void ShowTime(TimeSpan position)
    {
        time.Text = $"{position:mm\\:ss} / " + (total is { } duration ? $"{duration:mm\\:ss}" : "—");
        waveform.Progress = timeline.Maximum > .001 ? position.TotalSeconds / timeline.Maximum : 0;
    }

    [DllImport("user32.dll", EntryPoint = "GetWindowLongPtrW")]
    static extern nint GetWindowLongPtr(nint handle, int index);

    [DllImport("user32.dll", EntryPoint = "SetWindowLongPtrW")]
    static extern nint SetWindowLongPtr(nint handle, int index, nint value);
}
