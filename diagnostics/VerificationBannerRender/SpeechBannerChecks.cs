using System.IO;
using System.Reflection;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using LocalDictation.App.Views;
using LocalDictation.App.Services;
using LocalDictation.Core;
using NAudio.Wave;

static class SpeechBannerChecks
{
    const BindingFlags Fields = BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public;

    static IEnumerable<T> Descendants<T>(DependencyObject root) where T : DependencyObject
    {
        if (root is T found) yield return found;
        for (var i = 0; i < VisualTreeHelper.GetChildrenCount(root); i++)
            foreach (var child in Descendants<T>(VisualTreeHelper.GetChild(root, i))) yield return child;
    }

    static void VerifySelectionFallback()
    {
        var selection = typeof(BannerWindow).Assembly.GetType("LocalDictation.App.Services.ReadAloudSelection")!;
        var method = selection.GetMethod("ReadFromProviders", Fields | BindingFlags.Static);
        string? Read(Func<string?> focused, Func<string?> document, Func<bool> isCurrent)
            => (string?)method?.Invoke(null, [focused, document, isCurrent]);

        const string selected = "Selected chat message.";
        if (Read(() => "", () => selected, () => true) != selected)
            throw new InvalidOperationException("An empty focused field must allow the original document selection.");
        if (Read(() => selected, () => throw new InvalidOperationException("Document fallback ran unnecessarily."), () => true) != selected)
            throw new InvalidOperationException("The focused selection must win.");
        if (Read(() => " ", () => throw new InvalidOperationException("Document fallback ran for selected whitespace."), () => true) != " ")
            throw new InvalidOperationException("An actual whitespace selection must remain the source.");
        if (Read(() => null, () => throw new InvalidOperationException("Read outside the original focus."), () => false) is not null)
            throw new InvalidOperationException("A focus change must cancel document fallback.");
        var current = true;
        if (Read(() => null, () => { current = false; return selected; }, () => current) is not null)
            throw new InvalidOperationException("A document selection must be discarded if focus changes during read.");
    }

    static void VerifyTempo()
    {
        const int rate = ReadAloudPlayback.SampleRate;
        const int frequency = 400;
        var signal = new byte[rate * 2 * 4];
        for (var frame = 0; frame < signal.Length / 2; frame++)
        {
            var sample = (short)(Math.Sin(frame * 2 * Math.PI * frequency / rate) * 12000);
            System.Buffers.Binary.BinaryPrimitives.WriteInt16LittleEndian(signal.AsSpan(frame * 2, 2), sample);
        }
        var queue = new BufferedWaveProvider(new WaveFormat(rate, 16, 1), TimeSpan.FromSeconds(5)) { ReadFully = false };
        queue.AddSamples(signal, 0, signal.Length / 2);
        var done = false;
        var type = typeof(BannerWindow).Assembly.GetType("LocalDictation.App.Services.SpeechTempoWaveProvider")!;
        var player = (IWaveProvider)Activator.CreateInstance(type, queue, (Func<bool>)(() => done))!;
        var speed = type.GetProperty("Speed")!;
        var position = type.GetMethod("SourcePosition")!;
        int playedBytes = 0;
        var buffer = new byte[960];

        TimeSpan Position() => (TimeSpan)position.Invoke(player, [ (long)playedBytes ])!;
        int Read()
        {
            var read = player.Read(buffer.AsSpan());
            playedBytes += read;
            return read;
        }

        for (var n = 0; n < 15; n++) Read();
        var before = Position();
        speed.SetValue(player, 2d);
        var crossings = 0;
        short previous = 0;
        for (var n = 0; n < 30; n++)
        {
            Read();
            foreach (var sample in System.Runtime.InteropServices.MemoryMarshal.Cast<byte, short>(buffer))
            {
                if (previous < 0 && sample >= 0) crossings++;
                previous = sample;
            }
        }
        if (crossings is < 232 or > 248 || (Position() - before).TotalSeconds is < 1.0 or > 1.24)
            throw new InvalidOperationException($"Changing tempo should accelerate the source clock and preserve pitch (crossings={crossings}, source elapsed={Position() - before}).");
        for (var n = 0; n < 60; n++) Read();
        var waiting = Position();
        for (var n = 0; n < 15; n++) Read();
        if (Position() != waiting || buffer.Any(value => value != 0))
            throw new InvalidOperationException("Streaming silence must keep the device open without advancing the speech timeline.");

        speed.SetValue(player, 0.75d);
        queue.AddSamples(signal, signal.Length / 2, signal.Length / 2);
        done = true;
        var resumeAt = playedBytes;
        for (var n = 0; n < 150 && Read() > 0; n++) { }
        var outputTime = (playedBytes - resumeAt) / (2d * rate);
        if (Position() != TimeSpan.FromSeconds(4) || outputTime is < 2.55 or > 2.82)
            throw new InvalidOperationException($"The stream must resume slowly at the same point and drain its whole tail ({outputTime} s, {Position()}).");
        type.GetMethod("Clear")!.Invoke(player, null);
    }

    public static void Run(string output, List<string> checks)
    {
        VerifySelectionFallback();
        checks.Add("Read aloud uses the current document selection when the focused field has none");
        VerifyTempo();
        checks.Add("Read aloud playback tempo, pitch and source clock across a live change and underrun");
        var original = ThemeManager.Choice;
        try
        {
            foreach (var theme in new[] { "Light", "Dark" })
            {
                ThemeManager.Apply(theme);
                var type = typeof(BannerWindow).Assembly.GetType("LocalDictation.App.Views.SpeechBannerWindow")!;
                var saved = 0;
                var archived = 0;
                var selectedSpeed = 1d;
                var window = (Window)type.GetConstructors(Fields).Single().Invoke([
                    (Action)(() => {}), (Action)(() => saved++), (Action)(() => archived++), (Action)(() => {}),
                    (Action)(() => {}), (Action<TimeSpan>)(_ => {}), (Action<double>)(value => selectedSpeed = value)]);
                try
                {
                    var update = type.GetMethod("UpdateContent", Fields)!;
                    var time = type.GetMethod("UpdateTimeline", Fields)!;
                    var root = (FrameworkElement)window.Content;
                    var size = new Size(window.Width, window.Height);
                    void Layout()
                    {
                        root.Measure(size);
                        root.Arrange(new Rect(size));
                        root.UpdateLayout();
                    }
                    void Verify(ReadAloudState state, bool available, string status)
                    {
                        update.Invoke(window, [state, available, false, false, false]);
                        time.Invoke(window, [TimeSpan.FromSeconds(3), TimeSpan.FromSeconds(7), available, state == ReadAloudState.Preparing ? Array.Empty<float>() : Enumerable.Range(0,56).Select(i => i % 17 < 3 ? 0f : .25f + (i % 7) * .10f).ToArray()]);
                        Layout();
                        var play = Descendants<Button>(root).Single(b => AutomationProperties.GetName(b) is "Play audio" or "Pause audio");
                        var stop = Descendants<Button>(root).Single(b => AutomationProperties.GetName(b) == "Stop reading");
                        var gap = play.TranslatePoint(new Point(), root).X - stop.TranslatePoint(new Point(stop.ActualWidth,0), root).X;
                        if (Math.Abs(gap) > 4 || play.TranslatePoint(new Point(),root).Y != stop.TranslatePoint(new Point(),root).Y)
                            throw new InvalidOperationException("Play and Stop must be adjacent on one row.");
                        var rate = Descendants<Button>(root).Single(item => AutomationProperties.GetName(item).StartsWith("Playback speed,"));
                        var rateGap = rate.TranslatePoint(new Point(), root).X - play.TranslatePoint(new Point(play.ActualWidth, 0), root).X;
                        if (Math.Abs(rateGap) > 4 || rate.IsEnabled != (state != ReadAloudState.Preparing) ||
                            rate.ContextMenu.Items.Count != 6)
                            throw new InvalidOperationException("Playback speed must be adjacent to Play and offer the six rates.");
                        if (state == ReadAloudState.Playing)
                        {
                            var faster = rate.ContextMenu.Items.OfType<MenuItem>().Single(item => Equals(item.Header, "1.5×"));
                            faster.RaiseEvent(new RoutedEventArgs(MenuItem.ClickEvent));
                            type.GetMethod("UpdatePlaybackSpeed", Fields)!.Invoke(window, [selectedSpeed]);
                            if (selectedSpeed != 1.5 || !Equals(rate.Content, "1.5×") || !faster.IsChecked)
                                throw new InvalidOperationException("The speed button must reflect the selected rate.");
                        }
                        var save = Descendants<Button>(root).Single(item => AutomationProperties.GetName(item) == "Save audio as WAV");
                        var label = Descendants<TextBlock>(root).Single(item => item.Text == status);
                        if (window.ShowActivated || save.IsEnabled != available || label.Text.Length == 0 ||
                            !Descendants<TextBlock>(root).Any(item => item.Text == "Read aloud") ||
                            !Descendants<TextBlock>(root).Any(item => item.Text == (available ? "00:03 / 00:07" : "00:03 / —")) ||
                            !Descendants<Slider>(root).Any(item => item.IsEnabled == available) ||
                            !Descendants<FrameworkElement>(root).Any(item => item.ToolTip?.ToString() == "Drag to move the read-aloud banner"))
                            throw new InvalidOperationException("Read-aloud banner state or drag affordance changed.");
                        var history = Descendants<Button>(root).Single(item => AutomationProperties.GetName(item) == "Save to History");
                        if (history.IsEnabled != available || history.ActualWidth < 96)
                            throw new InvalidOperationException("Save to History is not visible or enabled at the right time.");
                        if (available)
                        {
                            save.RaiseEvent(new RoutedEventArgs(ButtonBase.ClickEvent));
                            history.RaiseEvent(new RoutedEventArgs(ButtonBase.ClickEvent));
                        }
                    }
                    Verify(ReadAloudState.Preparing, false, "Preparing audio…");
                    Verify(ReadAloudState.Playing, false, "Playing · generating more");
                    Verify(ReadAloudState.Paused, true, "Paused");
                    Verify(ReadAloudState.Finished, true, "Finished · WAV ready");
                    if (saved != 2 || archived != 2) throw new InvalidOperationException("The two save actions must be independent.");
                    update.Invoke(window, [ReadAloudState.Finished, true, false, true, false]);
                    Layout();
                    if (Descendants<Button>(root).Single(item => AutomationProperties.GetName(item) == "Saved to History").IsEnabled)
                        throw new InvalidOperationException("The banner can save the same audio to History twice.");
                    update.Invoke(window, [ReadAloudState.Finished, true, false, false, false]);
                    Layout();
                    Verify(ReadAloudState.Playing, true, "Playing");
                    var waveform = Descendants<AudioWaveformView>(root).Single();
                    var slider = Descendants<Slider>(root).Single();
                    var track = (Grid)VisualTreeHelper.GetParent(waveform);
                    if (track.Children[0] != waveform || track.Children[1] != slider ||
                        waveform.Peaks.Count != 56 || Math.Abs(waveform.Progress - 3d/7) > .0001)
                        throw new InvalidOperationException("The waveform must be behind the slider and follow its playback position.");
                    var bitmap = new RenderTargetBitmap((int)size.Width, (int)size.Height, 96, 96, PixelFormats.Pbgra32);
                    bitmap.Render(root);
                    var edge = new byte[32 * 4];
                    bitmap.CopyPixels(new Int32Rect(0, (int)size.Height / 2, 32, 1), edge, edge.Length, 0);
                    if (edge[3] != 0 || edge[^1] != 255 ||
                        Enumerable.Range(0, 32).Select(i => edge[i * 4 + 3]).Distinct().Count() < 10)
                        throw new InvalidOperationException("The side edge must fade smoothly to transparent.");
                    var png = new PngBitmapEncoder();
                    png.Frames.Add(BitmapFrame.Create(bitmap));
                    using var file = File.Create(Path.Combine(output, $"speech-banner-{theme.ToLowerInvariant()}.png"));
                    png.Save(file);
                    checks.Add("Read aloud capsule, drag grip, save action and state gating " + theme);
                }
                finally { window.Close(); }
            }
        }
        finally { ThemeManager.Apply(original); }
    }
}
