using System.Globalization;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Documents;
using System.Windows.Input;
using System.Windows.Threading;
using LocalDictation.Core;
using MaterialDesignThemes.Wpf;

namespace LocalDictation.App.Views;

internal sealed partial class ReadAloudHistoryPanel
{
    readonly TextBox readingSearch = new() { MinWidth = 140, Height = 48, Padding = new(16, 8, 16, 8) };
    readonly Popup readingFilters = new() { AllowsTransparency = true, StaysOpen = false, Placement = PlacementMode.Custom };
    readonly DatePicker savedFrom = HistoryPanel.FilterDatePicker(), savedTo = HistoryPanel.FilterDatePicker();
    readonly ComboBox readingModel = FilterChoice(), readingLanguage = FilterChoice(), readingVoice = FilterChoice();
    readonly HashSet<DatePicker> invalidReadingDates = [];
    readonly TextBlock readingFilterError = Ui.Text("", 12), filterCaption = Ui.Text("Filters", 13);
    readonly Grid readingFilterRow = new() { Margin = new(0, 0, 0, 8), Visibility = Visibility.Collapsed };
    readonly StackPanel readingFilterChips = new() { Orientation = Orientation.Horizontal };
    Button readingFilterButton = null!;
    Border readingFilterSurface = null!;
    ReadingFilter filter = new();
    bool resettingReadingFilters;

    sealed record ReadingFilter(DateOnly? From = null, DateOnly? To = null,
        string Model = "", string Language = "", string Voice = "");

    static ComboBox FilterChoice() => new() { DisplayMemberPath = "Value", SelectedValuePath = "Key" };

    FrameworkElement BuildReadingSearch()
    {
        const string label = "Search saved readings";
        HintAssist.SetHint(readingSearch, label);
        HintAssist.SetIsFloating(readingSearch, false);
        AutomationProperties.SetName(readingSearch, label);
        readingSearch.TextChanged += (_, _) => RefreshReadingResults();

        readingFilterButton = Ui.Button("Filters", ToggleReadingFilters);
        readingFilterButton.SetResourceReference(StyleProperty, "Md3OutlinedButton");
        readingFilterButton.Margin = new(8, 0, 0, 0);
        readingFilterButton.ToolTip = "Filter by saved date, model, language or voice";
        filterCaption.Margin = new(0);
        filterCaption.VerticalAlignment = VerticalAlignment.Center;
        var icon = new PackIcon { Kind = PackIconKind.Tune, Width = 18, Height = 18,
            Margin = new(0, 0, 6, 0), VerticalAlignment = VerticalAlignment.Center };
        readingFilterButton.Content = Ui.Row(icon, filterCaption);

        var searchRow = TwoColumns(readingSearch, readingFilterButton);
        searchRow.Margin = new(0, 0, 0, 12);
        var scroll = new ScrollViewer { Content = readingFilterChips, HorizontalScrollBarVisibility = ScrollBarVisibility.Auto,
            VerticalScrollBarVisibility = ScrollBarVisibility.Disabled, MaxHeight = 58 };
        AddColumns(readingFilterRow, scroll, Ui.Button("Clear filters", () => SetReadingFilter(new())));

        BuildReadingFilterPopup();
        RefreshReadingFilterChips();
        var toolbar = new StackPanel();
        toolbar.Children.Add(searchRow);
        toolbar.Children.Add(readingFilterRow);
        return toolbar;
    }

    static Grid TwoColumns(UIElement first, UIElement second, bool equal = false)
    {
        var row = new Grid();
        AddColumns(row, first, second, equal);
        return row;
    }

    static void AddColumns(Grid row, UIElement first, UIElement second, bool equal = false)
    {
        row.ColumnDefinitions.Add(new() { Width = new(1, GridUnitType.Star) });
        row.ColumnDefinitions.Add(new() { Width = equal ? new(1, GridUnitType.Star) : GridLength.Auto });
        row.Children.Add(first);
        Grid.SetColumn(second, 1);
        row.Children.Add(second);
    }

    void BuildReadingFilterPopup()
    {
        var form = new StackPanel();
        form.Children.Add(Ui.Text("Filter saved readings", 18, true));
        var first = new StackPanel { Margin = new(0, 0, 12, 0) };
        var last = new StackPanel();
        Ui.Label(first, "Saved from", savedFrom);
        Ui.Label(last, "Saved to", savedTo);
        form.Children.Add(TwoColumns(first, last, true));
        AddChoice("Model", readingModel);
        AddChoice("Language", readingLanguage);
        AddChoice("Voice", readingVoice);

        void AddChoice(string label, ComboBox choice)
        {
            var caption = Ui.Text(label, 12, true);
            caption.Margin = new(0, 8, 0, 4);
            form.Children.Add(caption);
            form.Children.Add(choice);
            AutomationProperties.SetLabeledBy(choice, caption);
            AutomationProperties.SetName(choice, label);
        }

        readingFilterError.SetResourceReference(TextBlock.ForegroundProperty, "Warning");
        AutomationProperties.SetLiveSetting(readingFilterError, AutomationLiveSetting.Polite);
        form.Children.Add(readingFilterError);
        var actions = new WrapPanel { HorizontalAlignment = HorizontalAlignment.Right };
        actions.Children.Add(Ui.Button("Clear filters", () => SetReadingFilter(new())));
        actions.Children.Add(Ui.Button("Cancel", () => CloseReadingFilters(true)));
        actions.Children.Add(Ui.Button("Apply", ApplyReadingFilter, true));
        form.Children.Add(actions);

        readingFilterSurface = new Border {
            Child = new ScrollViewer { Content = form, VerticalScrollBarVisibility = ScrollBarVisibility.Auto,
                HorizontalScrollBarVisibility = ScrollBarVisibility.Disabled, MaxHeight = 480 },
            Width = 400, Padding = new(16), BorderThickness = new(1)
        };
        readingFilterSurface.SetResourceReference(Border.BackgroundProperty, "SurfaceContainerHigh");
        readingFilterSurface.SetResourceReference(Border.BorderBrushProperty, "InputBorder");
        readingFilterSurface.SetResourceReference(Border.CornerRadiusProperty, "ShapeMedium");
        readingFilterSurface.SetResourceReference(TextElement.FontFamilyProperty, "MaterialDesignFont");
        readingFilterSurface.SetValue(TextElement.FontSizeProperty, 14d);
        readingFilterSurface.SetResourceReference(TextElement.ForegroundProperty, "Ink");
        AutomationProperties.SetName(readingFilterSurface, "Saved reading filters");
        KeyboardNavigation.SetTabNavigation(readingFilterSurface, KeyboardNavigationMode.Cycle);
        readingFilterSurface.PreviewKeyDown += (_, e) =>
        {
            if (e.Key == Key.Escape)
            {
                CloseReadingFilters(true);
                e.Handled = true;
            }
            else if (e.Key == Key.Enter && Keyboard.FocusedElement is not ButtonBase &&
                !savedFrom.IsDropDownOpen && !savedTo.IsDropDownOpen &&
                !readingModel.IsDropDownOpen && !readingLanguage.IsDropDownOpen && !readingVoice.IsDropDownOpen)
            {
                ApplyReadingFilter();
                e.Handled = true;
            }
        };

        foreach (var picker in new[] { savedFrom, savedTo })
        {
            picker.SetResourceReference(Control.ForegroundProperty, "Ink");
            void Edited()
            {
                if (!resettingReadingFilters && invalidReadingDates.Remove(picker) && invalidReadingDates.Count == 0)
                    ShowReadingFilterError("");
            }
            picker.DateValidationError += (_, e) =>
            {
                e.ThrowException = false;
                if (resettingReadingFilters) return;
                invalidReadingDates.Add(picker);
                ShowReadingFilterError("Enter or select a valid date. The applied filters have not changed.");
            };
            picker.SelectedDateChanged += (_, _) => Edited();
            picker.PreviewTextInput += (_, _) => Edited();
            picker.PreviewKeyDown += (_, e) =>
            {
                if (e.Key is Key.Back or Key.Delete || Keyboard.Modifiers.HasFlag(ModifierKeys.Control) && e.Key is Key.V or Key.X)
                    Edited();
            };
            DataObject.AddPastingHandler(picker, (_, _) => Edited());
            picker.CalendarClosed += (_, _) =>
            {
                if (picker.SelectedDate != null && HistoryPanel.ReadFilterDate(picker, out _)) Edited();
            };
        }

        readingFilters.Child = readingFilterSurface;
        readingFilters.PlacementTarget = readingFilterButton;
        readingFilters.CustomPopupPlacementCallback = (popup, trigger, _) =>
        {
            var right = readingFilterButton.TranslatePoint(new Point(trigger.Width, 0), this).X;
            var x = Math.Max(trigger.Width - popup.Width, trigger.Width - right);
            return [new(new(x, trigger.Height + 4), PopupPrimaryAxis.Horizontal),
                new(new(x, -popup.Height - 4), PopupPrimaryAxis.Horizontal)];
        };
        readingFilters.Opened += (_, _) => Dispatcher.BeginInvoke(DispatcherPriority.Loaded, (Action)(() =>
        {
            if (active && readingFilters.IsOpen) savedFrom.Focus();
        }));
        readingFilterButton.Unloaded += (_, _) => CloseReadingFilters(false);
    }

    void ToggleReadingFilters()
    {
        if (!active || PresentationSource.FromVisual(readingFilterButton) == null) return;
        if (readingFilters.IsOpen)
        {
            CloseReadingFilters(true);
            return;
        }

        resettingReadingFilters = true;
        try
        {
            savedFrom.SelectedDate = filter.From?.ToDateTime(TimeOnly.MinValue);
            savedTo.SelectedDate = filter.To?.ToDateTime(TimeOnly.MinValue);
            savedFrom.Text = savedFrom.SelectedDate?.ToString("d", CultureInfo.CurrentCulture) ?? "";
            savedTo.Text = savedTo.SelectedDate?.ToString("d", CultureInfo.CurrentCulture) ?? "";
            readingModel.SelectedValue = filter.Model;
            readingLanguage.SelectedValue = filter.Language;
            readingVoice.SelectedValue = filter.Voice;
            invalidReadingDates.Clear();
            ShowReadingFilterError("");
        }
        finally { resettingReadingFilters = false; }

        readingFilterSurface.Width = Math.Clamp(ActualWidth, 320, 400);
        readingFilters.IsOpen = true;
    }

    void CloseReadingFilters(bool restoreFocus)
    {
        readingFilters.IsOpen = false;
        if (restoreFocus && active && PresentationSource.FromVisual(readingFilterButton) != null)
            readingFilterButton.Focus();
    }

    void ShowReadingFilterError(string error)
    {
        readingFilterError.Text = error;
        readingFilterError.Visibility = error.Length == 0 ? Visibility.Collapsed : Visibility.Visible;
    }

    void ApplyReadingFilter()
    {
        if (!HistoryPanel.ReadFilterDate(savedFrom, out var from)) invalidReadingDates.Add(savedFrom);
        if (!HistoryPanel.ReadFilterDate(savedTo, out var to)) invalidReadingDates.Add(savedTo);
        if (invalidReadingDates.Count > 0)
        {
            ShowReadingFilterError("Enter valid saved dates before applying. The applied filters have not changed.");
            return;
        }
        if (from > to)
        {
            ShowReadingFilterError("Saved from must be on or before Saved to.");
            return;
        }
        SetReadingFilter(new(from, to, Choice(readingModel), Choice(readingLanguage), Choice(readingVoice)));
    }

    static string Choice(ComboBox choice) => choice.SelectedValue as string ?? "";

    void RefreshReadingFilterChoices()
    {
        Fill(readingModel, "All models", entries.Select(entry => entry.Preferences.Model), filter.Model, id => id);
        Fill(readingLanguage, "All languages", entries.Select(entry => entry.Preferences.Language), filter.Language, id => id.ToUpperInvariant());
        Fill(readingVoice, "All voices", entries.Select(entry => entry.Preferences.Voice), filter.Voice, id => id);

        static void Fill(ComboBox box, string all, IEnumerable<string> ids, string applied, Func<string, string> label)
        {
            var selection = Choice(box);
            box.ItemsSource = ids.Append(applied).Append(selection).Where(id => id.Length > 0)
                .Distinct(StringComparer.OrdinalIgnoreCase).OrderBy(id => id, StringComparer.OrdinalIgnoreCase)
                .Select(id => KeyValuePair.Create(id, label(id))).Prepend(KeyValuePair.Create("", all)).ToArray();
            box.SelectedValue = selection;
        }
    }

    void SetReadingFilter(ReadingFilter value)
    {
        filter = value;
        RefreshReadingFilterChips();
        RefreshReadingResults();
        CloseReadingFilters(true);
    }

    void RefreshReadingFilterChips()
    {
        readingFilterChips.Children.Clear();
        void Add(string label, ReadingFilter without) =>
            readingFilterChips.Children.Add(HistoryPanel.FilterChip(label, () => SetReadingFilter(without)));

        if (filter.From is { } from && filter.To is { } to)
            Add(from == to ? $"Saved: {from:d}" : $"Saved: {from:d} – {to:d}", filter with { From = null, To = null });
        else if (filter.From is { } start)
            Add($"Saved from: {start:d}", filter with { From = null });
        else if (filter.To is { } end)
            Add($"Saved to: {end:d}", filter with { To = null });
        if (filter.Model.Length > 0) Add("Model: " + filter.Model, filter with { Model = "" });
        if (filter.Language.Length > 0) Add("Language: " + filter.Language.ToUpperInvariant(), filter with { Language = "" });
        if (filter.Voice.Length > 0) Add("Voice: " + filter.Voice, filter with { Voice = "" });
        var count = readingFilterChips.Children.Count;
        readingFilterRow.Visibility = count > 0 ? Visibility.Visible : Visibility.Collapsed;
        filterCaption.Text = count > 0 ? $"Filters · {count}" : "Filters";
        AutomationProperties.SetHelpText(readingFilterButton, count > 0
            ? $"Open saved reading filters. {count} applied." : "Open saved reading filters. No filters applied.");
    }

    IEnumerable<ReadAloudHistoryEntry> MatchingReadings()
    {
        var terms = readingSearch.Text.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
        foreach (var entry in entries)
        {
            var saved = entry.SavedAt.LocalDateTime;
            var day = DateOnly.FromDateTime(saved);
            var voice = entry.Preferences;
            if (day < filter.From || day > filter.To ||
                !Includes(filter.Model, voice.Model) || !Includes(filter.Language, voice.Language) || !Includes(filter.Voice, voice.Voice))
                continue;

            if (terms.Length == 0 || SearchMatches(terms, entry, saved)) yield return entry;
        }

        static bool Includes(string selected, string actual) =>
            selected.Length == 0 || string.Equals(selected, actual, StringComparison.OrdinalIgnoreCase);
    }

    static bool SearchMatches(string[] terms, ReadAloudHistoryEntry entry, DateTime saved)
    {
        var fields = string.Join(" ", entry.Text, entry.Preferences.Model, entry.Preferences.Language,
            entry.Preferences.Voice, saved.ToString("d"), saved.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture));
        const CompareOptions comparison = CompareOptions.IgnoreCase | CompareOptions.IgnoreNonSpace;
        return terms.All(term => CultureInfo.InvariantCulture.CompareInfo.IndexOf(fields, term, comparison) >= 0);
    }
}
