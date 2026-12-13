using System.ComponentModel;
using System.Security.Cryptography;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Data;
using System.Windows.Input;
using LocalDictation.Core;

namespace LocalDictation.App.Views;

internal sealed partial class ReadAloudHistoryPanel : UserControl, IDisposable
{
    readonly AppController controller;
    readonly ReadAloudHistoryStore store;
    readonly Func<Task<SpeechModelInfo[]>> loadModels;
    readonly Func<string, SpeechPreferences, Task> playReading;
    readonly ListBox items = new() { MaxHeight = 260 };
    readonly TextBlock message = Ui.Text("", 13);
    readonly TextBlock metadata = Ui.Text("", 12);
    readonly TextBox text = new() {
        IsReadOnly = true, TextWrapping = TextWrapping.Wrap, AcceptsReturn = true,
        VerticalScrollBarVisibility = ScrollBarVisibility.Auto, MinHeight = 112, MaxHeight = 220,
        VerticalContentAlignment = VerticalAlignment.Top, FontSize = 15,
        Padding = new(12, 8, 12, 8)
    };
    readonly HistoryAudioPlayerControl player = new(audioLabel: "Read-aloud audio");
    readonly Button export, render, play;
    readonly Border detailCard;
    readonly StackPanel renderOptions = new() { Visibility = Visibility.Collapsed };
    readonly ComboBox models = new() { DisplayMemberPath = nameof(SpeechModelInfo.Name) };
    readonly ComboBox voices = new() { DisplayMemberPath = nameof(SpeechVoiceInfo.Name) };
    Func<ReadAloudHistoryEntry, bool> confirmDelete;
    bool active, refreshing, disposed, loadingModels;
    Guid? selectedId, preferredSelectionId;
    IReadOnlyList<ReadAloudHistoryEntry> entries = [];

    public ReadAloudHistoryPanel(AppController controller, Func<Task<SpeechModelInfo[]>> loadModels)
    {
        this.controller = controller;
        store = controller.SpeechHistory;
        this.loadModels = loadModels;
        playReading = controller.PlayHistorySpeech;
        confirmDelete = ConfirmDelete;
        AutomationProperties.SetName(items, "Saved readings");
        AutomationProperties.SetName(text, "Text read aloud");
        ScrollViewer.SetHorizontalScrollBarVisibility(items, ScrollBarVisibility.Disabled);
        var itemStyle = new Style(typeof(ListBoxItem), (Style)FindResource(typeof(ListBoxItem)));
        itemStyle.Setters.Add(new Setter(HorizontalContentAlignmentProperty, HorizontalAlignment.Stretch));
        itemStyle.Setters.Add(new Setter(MaxWidthProperty, new Binding(nameof(ActualWidth)) {
            RelativeSource = new(RelativeSourceMode.FindAncestor, typeof(ScrollContentPresenter), 1)
        }));
        items.ItemContainerStyle = itemStyle;
        items.ItemTemplate = RowTemplate();
        items.SelectionChanged += (_, _) =>
        {
            if (refreshing || !active) return;
            preferredSelectionId = Selected?.Id;
            LoadSelection();
        };
        items.PreviewKeyDown += (_, e) =>
        {
            if (e.Key != Key.Delete || e.IsRepeat || Selected is not { } entry) return;
            e.Handled = true;
            Delete(entry);
        };
        player.PlaybackError += _ => ShowMessage("Could not play the saved audio. Check your audio output.");

        render = Ui.Button("Read with another model…", () => _ = ShowRenderOptions());
        render.SetResourceReference(StyleProperty, "Md3OutlinedButton");
        render.Margin = new(0, 0, 8, 0);
        export = Ui.Button("Save as WAV", Export);
        var actions = new WrapPanel { Margin = new(0, 8, 0, 0) };
        actions.Children.Add(render);
        actions.Children.Add(export);

        play = Ui.Button("Play", () => _ = Render(), true);
        var cancel = Ui.Button("Cancel", HideRenderOptions);
        Ui.Label(renderOptions, "Speech model", models);
        Ui.Label(renderOptions, "Voice", voices);
        renderOptions.Children.Add(Ui.Row(play, cancel));
        models.SelectionChanged += (_, _) =>
        {
            voices.ItemsSource = (models.SelectedItem as SpeechModelInfo)?.Voices;
            voices.SelectedIndex = voices.Items.Count > 0 ? 0 : -1;
        };
        voices.SelectionChanged += (_, _) => play.IsEnabled = voices.SelectedItem != null;

        metadata.Margin = new(0, 0, 0, 8);
        metadata.SetResourceReference(TextBlock.ForegroundProperty, "Muted");
        var detail = new StackPanel();
        detail.Children.Add(metadata);
        detail.Children.Add(text);
        detail.Children.Add(actions);
        detail.Children.Add(renderOptions);
        var list = Ui.Card(items);
        list.Padding = new(0);
        list.Margin = new(0);
        detailCard = Ui.Card(detail);
        detailCard.Padding = new(16, 12, 16, 12);
        detailCard.Margin = new(0);
        var browse = new Grid();
        var listColumn = new ColumnDefinition();
        var detailColumn = new ColumnDefinition();
        browse.ColumnDefinitions.Add(listColumn);
        browse.ColumnDefinitions.Add(detailColumn);
        browse.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
        browse.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
        browse.Children.Add(list);
        browse.Children.Add(detailCard);
        void ArrangeBrowse(bool narrow)
        {
            listColumn.Width = narrow ? new(1, GridUnitType.Star) : new(212);
            detailColumn.Width = narrow ? new(0) : new(1, GridUnitType.Star);
            Grid.SetColumn(detailCard, narrow ? 0 : 1);
            Grid.SetRow(detailCard, narrow ? 1 : 0);
            detailCard.Margin = narrow ? new(0, 8, 0, 0) : new(8, 0, 0, 0);
            items.MaxHeight = narrow ? 144 : 260;
        }
        ArrangeBrowse(false);
        browse.SizeChanged += (_, e) => ArrangeBrowse(e.NewSize.Width < 510);

        message.Margin = new(0, 8, 0, 0);
        message.SetResourceReference(TextBlock.ForegroundProperty, "Muted");
        AutomationProperties.SetLiveSetting(message, AutomationLiveSetting.Polite);
        player.Margin = new(0, 8, 0, 0);
        var content = new StackPanel();
        content.Children.Add(browse);
        content.Children.Add(player);
        content.Children.Add(message);
        var layout = new DockPanel();
        var toolbar = BuildReadingSearch();
        DockPanel.SetDock(toolbar, Dock.Top);
        layout.Children.Add(toolbar);
        layout.Children.Add(new ScrollViewer { Content = content, VerticalScrollBarVisibility = ScrollBarVisibility.Auto });
        Content = layout;
        ToolTipService.SetShowOnDisabled(render, true);
        UpdateActions(false);
        text.Visibility = Visibility.Collapsed;
    }

    DataTemplate RowTemplate()
    {
        var root = new FrameworkElementFactory(typeof(Grid));
        var copy = new FrameworkElementFactory(typeof(StackPanel));
        copy.SetValue(MarginProperty, new Thickness(0, 0, 28, 0));
        var date = new FrameworkElementFactory(typeof(TextBlock));
        date.SetValue(TextBlock.FontSizeProperty, 12d);
        date.SetValue(StyleProperty, HistoryPanel.SelectedTextStyle("Ink"));
        date.SetBinding(TextBlock.TextProperty, new Binding(nameof(Row.Date)));
        copy.AppendChild(date);
        var preview = new FrameworkElementFactory(typeof(TextBlock));
        preview.SetValue(StyleProperty, HistoryPanel.SelectedTextStyle("Muted"));
        preview.SetValue(TextBlock.TextWrappingProperty, TextWrapping.Wrap);
        preview.SetValue(TextBlock.TextTrimmingProperty, TextTrimming.CharacterEllipsis);
        preview.SetValue(MaxHeightProperty, 36d);
        preview.SetBinding(TextBlock.TextProperty, new Binding(nameof(Row.Preview)));
        copy.AppendChild(preview);
        root.AppendChild(copy);
        root.AppendChild(HistoryPanel.CreateRowDeleteButton(this, "Delete saved reading…", "Entry.SavedAt",
            "Delete saved reading from {0:g}", (sender, args) =>
            {
                args.Handled = true;
                if (sender is FrameworkElement { DataContext: Row row }) Delete(row.Entry);
            }));
        return new DataTemplate(typeof(Row)) { VisualTree = root };
    }

    public void SetActive(bool value)
    {
        if (active == value || disposed) return;
        active = value;
        if (value) Refresh();
        else
        {
            readingFilters.IsOpen = false;
            player.Clear();
            text.Clear();
            entries = [];
            items.ItemsSource = null;
            HideRenderOptions();
        }
    }

    public void Refresh()
    {
        if (!active) return;

        try { entries = store.Load(); }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            ShowMessage("Could not open Read aloud history.");
            return;
        }

        if (preferredSelectionId is { } preferred && !entries.Any(entry => entry.Id == preferred))
            preferredSelectionId = null;
        RefreshReadingFilterChoices();
        RefreshReadingResults();
        if (store.Errors.Count > 0) ShowMessage("Some saved readings could not be opened.");
    }

    void RefreshReadingResults()
    {
        if (!active) return;

        var rows = MatchingReadings().Select(entry => new Row(entry)).ToArray();
        if (rows.Length > 0 && items.ItemsSource is Row[] previous && previous.SequenceEqual(rows)) return;

        refreshing = true;
        try
        {
            items.ItemsSource = rows;
            items.SelectedItem = rows.FirstOrDefault(row => row.Entry.Id == preferredSelectionId)
                ?? rows.FirstOrDefault();
            preferredSelectionId ??= Selected?.Id;
        }
        finally { refreshing = false; }

        items.Visibility = detailCard.Visibility = rows.Length > 0 ? Visibility.Visible : Visibility.Collapsed;
        if (Selected?.Id != selectedId || !player.HasAudio) LoadSelection();
    }

    ReadAloudHistoryEntry? Selected => (items.SelectedItem as Row)?.Entry;

    void LoadSelection()
    {
        if (!active) return;
        HideRenderOptions();
        player.Clear();
        UpdateActions(false);
        selectedId = Selected?.Id;
        var entry = Selected;
        text.Text = entry is null ? "" : entry.Text ?? "Text was not saved with this entry.";
        text.Visibility = entry is null ? Visibility.Collapsed : Visibility.Visible;
        metadata.Text = entry is null ? "" :
            $"{entry.Preferences.Model} · {entry.Preferences.Voice} · {entry.Preferences.Language.ToUpperInvariant()}";
        if (entry is null)
        {
            ShowMessage(entries.Count > 0
                ? "No saved readings match. Change your search or filters."
                : "Use Save to History in the Read aloud banner to keep text and audio here.");
            return;
        }

        try
        {
            player.LoadAudio(store.ReadAudio(entry.Id), ReadAloudPlayback.SampleRate);
            UpdateActions(true);
            ShowMessage("");
        }
        catch (Exception ex) when (ex is IOException or InvalidDataException or UnauthorizedAccessException or Win32Exception or ArgumentException)
        {
            ShowMessage("Could not open the saved audio.");
        }
    }

    void UpdateActions(bool audioAvailable)
    {
        player.Visibility = export.Visibility = audioAvailable ? Visibility.Visible : Visibility.Collapsed;
        render.Visibility = Selected is null ? Visibility.Collapsed : Visibility.Visible;
        render.IsEnabled = !loadingModels && !string.IsNullOrWhiteSpace(Selected?.Text);
        render.ToolTip = loadingModels ? "Loading local speech models…" :
            render.IsEnabled ? null : "Source text is needed to synthesize another version.";
    }

    void ShowMessage(string value)
    {
        message.Text = value;
        message.Visibility = value.Length == 0 ? Visibility.Collapsed : Visibility.Visible;
    }

    bool ConfirmDelete(ReadAloudHistoryEntry entry)
    {
        if (!controller.SetShortcutCapture(true))
        {
            ShowMessage("Finish the current operation before deleting this reading.");
            return false;
        }
        try { return DeleteDictationDialog.ConfirmReading(Window.GetWindow(this), entry); }
        finally { controller.SetShortcutCapture(false); }
    }

    void Delete(ReadAloudHistoryEntry entry)
    {
        if (!active || !confirmDelete(entry) || !active) return;
        try
        {
            store.Delete(entry.Id);
            Refresh();
            ShowMessage("Reading deleted.");
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            ShowMessage("Could not delete the saved reading. Try again.");
        }
    }

    async Task ShowRenderOptions()
    {
        if (loadingModels || Selected is not { Text: { Length: > 0 } } entry) return;
        loadingModels = true;
        ShowMessage("Loading local speech models…");
        UpdateActions(player.HasAudio);
        try
        {
            var catalog = await loadModels();
            if (!active || Selected?.Id != entry.Id) return;
            var alternatives = catalog.Where(model => model.Installed && model.Id != entry.Preferences.Model &&
                model.Languages.Contains(entry.Preferences.Language) && model.Voices.Length > 0).ToArray();
            models.ItemsSource = alternatives;
            models.SelectedIndex = alternatives.Length > 0 ? 0 : -1;
            renderOptions.Visibility = alternatives.Length > 0 ? Visibility.Visible : Visibility.Collapsed;
            ShowMessage(alternatives.Length > 0 ? "" : "Install another speech model for this language in Models.");
            if (alternatives.Length > 0)
            {
                renderOptions.BringIntoView();
                models.Focus();
            }
        }
        catch (Exception ex) when (ex is HttpRequestException or IOException or InvalidOperationException
            or ArgumentException or OperationCanceledException or System.Text.Json.JsonException)
        {
            if (active && Selected?.Id == entry.Id) ShowMessage("Could not load the local speech models.");
        }
        finally
        {
            loadingModels = false;
            if (!disposed) UpdateActions(player.HasAudio);
        }
    }

    void HideRenderOptions()
    {
        renderOptions.Visibility = Visibility.Collapsed;
        models.ItemsSource = null;
    }

    Task Render()
    {
        if (!active || Selected is not { Text: { Length: > 0 } } entry ||
            models.SelectedItem is not SpeechModelInfo model || voices.SelectedItem is not SpeechVoiceInfo voice)
            return Task.CompletedTask;
        var preferences = entry.Preferences with { Model = model.Id, Voice = voice.Id };
        HideRenderOptions();
        player.StopPlayback();
        return playReading(entry.Text, preferences);
    }

    void Export()
    {
        if (!active || Selected is not { } entry) return;
        byte[]? wave = null;
        try
        {
            wave = store.ReadAudio(entry.Id);
            if (SpeechWaveExport.Save(wave, Window.GetWindow(this))) ShowMessage("WAV saved.");
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or Win32Exception or ArgumentException)
        {
            ShowMessage("Could not save the WAV. Check that the saved audio is available and the destination is writable.");
        }
        finally { if (wave is not null) CryptographicOperations.ZeroMemory(wave); }
    }

    public void Dispose()
    {
        SetActive(false);
        disposed = true;
        player.Dispose();
    }

    sealed record Row(ReadAloudHistoryEntry Entry)
    {
        public string Date => $"{Entry.SavedAt.LocalDateTime:dd MMM · HH:mm} · {TimeSpan.FromSeconds(Entry.DurationSeconds):mm\\:ss}";
        public string Preview => Entry.Text?.ReplaceLineEndings(" ").Trim() ?? "Audio only";
    }
}
