using System.Globalization;
using System.Net.Http;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Threading;
using LocalDictation.Core;

namespace LocalDictation.App.Views;

public sealed partial class SettingsWindow
{
    readonly ComboBox speechModel = new() { DisplayMemberPath = "Name", SelectedValuePath = "Id" };
    readonly ComboBox speechLanguage = new() { DisplayMemberPath = "Label", SelectedValuePath = "Value" };
    readonly ComboBox speechVoice = new() { DisplayMemberPath = "Name", SelectedValuePath = "Id" };
    readonly ComboBox speechTempo = new() { DisplayMemberPath = "Label", SelectedValuePath = "Value" };
    readonly ComboBox speechManagedModel = new() { DisplayMemberPath = "Name", SelectedValuePath = "Id" };
    readonly WrapPanel preferredSpeechLanguages = new();
    string speechLanguageSignature = "";
    readonly TextBlock speechCatalogStatus = Ui.Text("", 12);
    readonly TextBlock speechStatus = Ui.Text("", 12);
    readonly TextBlock speechModelStatus = Ui.Text("", 12);
    readonly TextBlock speechModelDetails = Ui.Text("", 12);
    Button playSpeechSample = null!, testSpeechModel = null!, installSpeechModel = null!, removeSpeechModel = null!;
    FrameworkElement speechModelCard = null!;
    SpeechModelInfo[] speechCatalog = [];
    SpeechModelInfo[]? renderedSpeechCatalog;
    SpeechPreferences? renderedSpeechChoice;
    string? speechCatalogEndpoint;
    bool updatingSpeechChoices, loadingSpeechCatalog, changingSpeechModel;
    string speechCatalogMessage = "Loading local speech models…";
    string speechModelMessage = "";

    sealed record SpeechOption<T>(T Value, string Label);

    UIElement ReadAloudPage()
    {
        var section = new StackPanel();
        section.Children.Add(Ui.Text("Read aloud", 18, true));
        AddSpeechField(section, "Speech model", speechModel);
        AddSpeechField(section, "Language", speechLanguage);
        const string help = "In Auto, the text is matched against your preferred languages supported by the selected model. Clear all tags to use every supported language. Short or unclear text can use the first available preference.";
        section.Children.Add(PreferredLanguagesPanel.Heading(help));
        section.Children.Add(preferredSpeechLanguages);
        AutomationProperties.SetName(preferredSpeechLanguages, "Preferred Auto languages for Read aloud");
        AutomationProperties.SetHelpText(preferredSpeechLanguages, help);
        var voiceField = new StackPanel();
        var speedField = new StackPanel();
        AddSpeechField(voiceField, "Voice", speechVoice);
        speechTempo.Width = 84;
        AddSpeechField(speedField, "Speed", speechTempo,
            "This sets the pace the voice model uses when generating audio and affects saved WAV files. " +
            "The playback speed button (1× by default) in the Read aloud banner changes only the current playback, keeping the voice pitch and saved audio unchanged.");
        var voiceAndSpeed = new Grid
        {
            ColumnDefinitions =
            {
                new() { Width = new GridLength(1, GridUnitType.Star) },
                new() { Width = new GridLength(16) },
                new() { Width = GridLength.Auto }
            }
        };
        voiceAndSpeed.Children.Add(voiceField);
        Grid.SetColumn(speedField, 2);
        voiceAndSpeed.Children.Add(speedField);
        section.Children.Add(voiceAndSpeed);
        section.Children.Add(Ui.Text("Kubo Note uses this voice and speed for Slovak answers.", 12));
        speechTempo.ItemsSource = Enumerable.Range(7, 9)
            .Select(n => new SpeechOption<double>(n / 10.0, $"{n / 10.0:0.0}×")).ToArray();
        foreach (var choice in new[] { speechModel, speechLanguage, speechVoice, speechTempo })
            choice.SelectionChanged += (_, _) => SaveSpeechSelection();

        playSpeechSample = Ui.Button("Play sample", () => _ = PlaySelectedSpeechSample(), true);
        var actions = new WrapPanel();
        actions.Children.Add(playSpeechSample);
        actions.Children.Add(Ui.Button("Manage speech models", () => NavigateToSpeechSetting(MainSection.Models, speechManagedModel)));
        actions.Children.Add(Ui.Button("Keyboard shortcuts", () => NavigateToSpeechSetting(MainSection.General, readShortcutEdit)));
        section.Children.Add(actions);
        ConfigureSpeechStatus(speechCatalogStatus, section);
        ConfigureSpeechStatus(speechStatus, section);

        var page = new StackPanel { Margin = new(0, 8, 8, 0) };
        page.Children.Add(Ui.Card(section));
        return new ScrollViewer {
            Content = page, VerticalScrollBarVisibility = ScrollBarVisibility.Auto,
            HorizontalScrollBarVisibility = ScrollBarVisibility.Disabled,
            MaxWidth = 880, HorizontalAlignment = HorizontalAlignment.Stretch
        };
    }

    FrameworkElement SpeechModelsSection()
    {
        var section = new StackPanel();
        section.Children.Add(Ui.Text("Speech synthesis", 18, true));
        AddSpeechField(section, "Speech model", speechManagedModel);
        ConfigureSpeechStatus(speechModelDetails, section);
        speechManagedModel.SelectionChanged += (_, _) => RefreshSpeechModelActions();
        var actions = new WrapPanel();
        installSpeechModel = Ui.Button("Download model", () => _ = ChangeSpeechModel(true), true);
        testSpeechModel = Ui.Button("Test voice", () => _ = TestSelectedSpeechModel());
        removeSpeechModel = Ui.Button("Remove model", () => _ = ChangeSpeechModel(false));
        actions.Children.Add(installSpeechModel);
        actions.Children.Add(testSpeechModel);
        actions.Children.Add(removeSpeechModel);
        actions.Children.Add(Ui.Button("Refresh", () => _ = RefreshSpeechCatalog()));
        section.Children.Add(actions);
        ConfigureSpeechStatus(speechModelStatus, section);
        speechModelCard = Ui.Card(section);
        return speechModelCard;
    }

    static void AddSpeechField(Panel parent, string label, ComboBox control, string? helpText = null)
    {
        var caption = Ui.Text(label, 12, true);
        caption.Margin = new(0, 8, 0, 4);
        parent.Children.Add(caption);
        control.Margin = new(0, 0, 0, 8);
        AutomationProperties.SetName(control, label);
        parent.Children.Add(helpText is null ? control : Ui.SettingRow(control, SettingsHelp.Create(label, helpText)));
    }

    static void SetSpeechStatus(TextBlock control, string? message)
    {
        control.Text = message ?? "";
        control.Visibility = string.IsNullOrEmpty(message) ? Visibility.Collapsed : Visibility.Visible;
    }

    static void ConfigureSpeechStatus(TextBlock status, Panel parent)
    {
        status.TextWrapping = TextWrapping.Wrap;
        AutomationProperties.SetLiveSetting(status, AutomationLiveSetting.Polite);
        parent.Children.Add(status);
    }

    void NavigateToSpeechSetting(MainSection page, FrameworkElement target)
    {
        shell.Search.Clear();
        navigation.SelectedIndex = (int)page;
        Dispatcher.BeginInvoke(DispatcherPriority.Loaded, (Action)(() =>
        {
            if (page == MainSection.Models) speechModelCard.BringIntoView();
            target.BringIntoView();
            target.Focus();
        }));
    }

    async Task<SpeechModelInfo[]> LoadHistorySpeechModels()
    {
        using var api = new ApiClient(controller.Settings);
        return await api.SpeechModels();
    }

    async Task RefreshSpeechCatalog()
    {
        if (closed || loadingSpeechCatalog || changingSpeechModel) return;
        loadingSpeechCatalog = true;
        var settings = controller.Settings;
        speechCatalogMessage = "Loading local speech models…";
        RefreshSpeechControls();
        try
        {
            using var api = new ApiClient(settings, TimeSpan.FromSeconds(5));
            var health = await api.Get("/health");
            if (health.TryGetProperty("capabilities", out var capabilities) &&
                capabilities.TryGetProperty("speech_models", out var available) && available.GetBoolean())
            {
                speechCatalog = await api.SpeechModels();
                speechCatalogMessage = "";
            }
            else
            {
                speechCatalog = [];
                speechCatalogMessage = "Start the updated local speech service to manage voices.";
            }
            speechCatalogEndpoint = settings.Endpoint;
        }
        catch (Exception error) when (error is HttpRequestException or IOException or InvalidOperationException or
                                      ArgumentException or OperationCanceledException or System.Text.Json.JsonException)
        {
            speechCatalog = [];
            speechCatalogEndpoint = settings.Endpoint;
            speechCatalogMessage = error is InvalidOperationException ? error.Message : "The local speech service is unavailable. Select Refresh in Models.";
        }
        finally
        {
            loadingSpeechCatalog = false;
            if (!closed)
            {
                RefreshSpeechControls();
                RefreshInstalledModels();
            }
        }
    }

    void RefreshSpeechControls()
    {
        if (playSpeechSample is null || updatingSpeechChoices || closed) return;
        updatingSpeechChoices = true;
        try
        {
            RefreshNoteSpeechModel();
            var selected = controller.Settings.Speech;
            var current = speechCatalogEndpoint == controller.Settings.Endpoint ? speechCatalog : [];
            if (renderedSpeechCatalog != current || renderedSpeechChoice != selected)
            {
                var manage = (speechManagedModel.SelectedValue as string) ?? selected.Model;
                speechModel.ItemsSource = current.Where(model => model.Installed).ToArray();
                speechModel.SelectedValue = selected.Model;
                speechManagedModel.ItemsSource = current;
                speechManagedModel.SelectedValue = manage;
                if (speechManagedModel.SelectedIndex < 0 && current.Length > 0)
                    speechManagedModel.SelectedIndex = 0;
                if (speechModel.SelectedItem is SpeechModelInfo model)
                {
                    speechLanguage.ItemsSource = new[] { SpeechPreferences.AutoLanguage }.Concat(model.Languages).Select(code => new SpeechOption<string>(code, SpeechLanguageName(code))).ToArray();
                    speechVoice.ItemsSource = model.Id == "supertonic-3"
                        ? model.Voices.Select(WithSupertonicVoiceLabel).ToArray()
                        : model.Voices;
                }
                else
                {
                    speechLanguage.ItemsSource = null;
                    speechVoice.ItemsSource = null;
                }
                speechLanguage.SelectedValue = selected.Language;
                speechVoice.SelectedValue = selected.Voice;
                speechTempo.SelectedValue = selected.Speed;
                renderedSpeechCatalog = current;
                renderedSpeechChoice = selected;
            }
            RefreshSpeechLanguageTags(current);
            var noAutoLanguage = selected.Language == SpeechPreferences.AutoLanguage &&
                speechModel.SelectedItem is SpeechModelInfo activeModel &&
                SpeechPreferences.AutoCandidates(activeModel.Languages, controller.Settings.SpeechPreferredLanguages).Length == 0;
            var valid = speechModel.SelectedItem is SpeechModelInfo && !noAutoLanguage &&
                        speechLanguage.SelectedItem is not null && speechVoice.SelectedItem is not null;
            playSpeechSample.IsEnabled = controller.IsReadingAloud || (valid && !controller.IsBusy);
            SetSpeechAction(playSpeechSample, controller.IsReadingAloud ? "Stop reading" : "Play sample");
            SetSpeechStatus(speechCatalogStatus, speechCatalogMessage.Length > 0 ? speechCatalogMessage :
                noAutoLanguage ? "Keep at least one preferred Auto language supported by this model, or clear the tags." :
                valid ? "" : "Choose an installed model, language and voice.");
            SetSpeechStatus(speechStatus, controller.SpeechMessage);
            SetSpeechStatus(speechModelStatus, speechModelMessage.Length > 0 ? speechModelMessage :
                speechCatalogMessage.Length > 0 ? speechCatalogMessage : controller.SpeechMessage);
            RefreshSpeechModelActions();
        }
        finally { updatingSpeechChoices = false; }
    }

    static SpeechVoiceInfo WithSupertonicVoiceLabel(SpeechVoiceInfo voice)
    {
        // Display names published in the Supertone Supertonic 3 demo.
        var name = voice.Id switch
        {
            "F1" => "Sarah",
            "F2" => "Lily",
            "F3" => "Jessica",
            "F4" => "Olivia",
            "F5" => "Emily",
            "M1" => "Alex",
            "M2" => "James",
            "M3" => "Robert",
            "M4" => "Sam",
            "M5" => "Daniel",
            _ => null
        };
        return name is null ? voice : voice with { Name = $"{name} ({voice.Id})" };
    }

    void RefreshSpeechLanguageTags(IEnumerable<SpeechModelInfo> catalog)
    {
        var supported = catalog.Where(model => model.Installed).SelectMany(model => model.Languages)
            .Distinct(StringComparer.Ordinal).OrderBy(code => code, StringComparer.Ordinal).ToArray();
        var preferred = controller.Settings.SpeechPreferredLanguages;
        var signature = string.Join(",", preferred) + "/" + string.Join(",", supported);
        if (speechLanguageSignature == signature) return;
        speechLanguageSignature = signature;
        preferredSpeechLanguages.Children.Clear();
        preferredSpeechLanguages.Children.Add(new PreferredLanguagesPanel(preferred, supported.Select(code => new SpeechLanguage(code)),
            code => ChangePreferredSpeechLanguage(code, false), code => ChangePreferredSpeechLanguage(code, true)));
    }

    void ChangePreferredSpeechLanguage(string code, bool add)
    {
        var settings = Snapshot();
        if (add && !settings.SpeechPreferredLanguages.Contains(code)) settings.SpeechPreferredLanguages.Add(code);
        else if (!add) settings.SpeechPreferredLanguages.Remove(code);
        Persist(settings);
        RefreshSpeechControls();
    }

    static string SpeechLanguageName(string code)
    {
        if (code == SpeechPreferences.AutoLanguage) return "Auto";
        try { return CultureInfo.GetCultureInfo(code).EnglishName; }
        catch (CultureNotFoundException) { return code; }
    }

    void SaveSpeechSelection()
    {
        if (updatingSpeechChoices || loading || speechModel.SelectedItem is not SpeechModelInfo model) return;

        var saved = controller.Settings.Speech;
        bool changedModel = model.Id != saved.Model;
        var previousLanguage = changedModel ? saved.Language : speechLanguage.SelectedValue as string;
        var previousVoice = changedModel ? saved.Voice : speechVoice.SelectedValue as string;
        var speed = speechTempo.SelectedValue is double chosenSpeed ? chosenSpeed : saved.Speed;
        SaveSpeechPreferences(model, previousLanguage, previousVoice, speed);
    }

    void SaveSpeechPreferences(SpeechModelInfo model, string? language, string? voiceId, double speed)
    {
        var languageCode = language == SpeechPreferences.AutoLanguage || model.Languages.Contains(language) ? language! :
            model.Languages.Contains("sk") ? "sk" : model.Languages.First();
        var voice = model.Voices.FirstOrDefault(item => item.Id == voiceId) ?? model.Voices.First();
        var next = Snapshot();
        next.Speech = new(model.Id, languageCode, voice.Id, speed);
        Persist(next);
        renderedSpeechChoice = null;
        RefreshSpeechControls();
    }

    Task PlaySelectedSpeechSample()
    {
        var selected = controller.Settings.Speech;
        var sampleLanguage = selected.Language == SpeechPreferences.AutoLanguage &&
            speechModel.SelectedItem is SpeechModelInfo model
            ? SpeechPreferences.AutoCandidates(model.Languages, controller.Settings.SpeechPreferredLanguages).FirstOrDefault()
            : null;
        return controller.PlaySpeechSample(selected, sampleLanguage);
    }

    Task TestSelectedSpeechModel() => speechManagedModel.SelectedItem is SpeechModelInfo model
        ? TestSpeechModel(model) : Task.CompletedTask;

    async Task TestSpeechModel(SpeechModelInfo model)
    {
        if (!model.Installed || changingSpeechModel || (controller.IsBusy && !controller.IsReadingAloud))
            return;
        if (controller.IsReadingAloud)
        {
            controller.StopReadAloud();
            return;
        }
        if (model.Languages.Length == 0 || model.Voices.Length == 0) return;
        var settings = controller.Settings;
        var selected = settings.Speech;
        var language = model.Languages.Contains(selected.Language) ? selected.Language :
            SpeechPreferences.AutoCandidates(model.Languages, settings.SpeechPreferredLanguages).FirstOrDefault()
            ?? model.Languages.First();
        var voice = model.Id == selected.Model && model.Voices.Any(voice => voice.Id == selected.Voice)
            ? selected.Voice : model.Voices[0].Id;
        var passed = await controller.PlaySpeechSample(new(model.Id, language, voice, selected.Speed), testModel: true);
        if (closed || settings.Endpoint != controller.Settings.Endpoint) return;
        var status = passed ? $"{model.Name}: sample generated. Test passed for this session." : controller.SpeechMessage;
        if (status.Length > 0)
        {
            speechModelMessage = status;
            modelActionStatus.Text = status;
        }
        RefreshSpeechControls();
        RefreshInstalledModels();
    }

    static void SetSpeechAction(Button button, string label)
    {
        button.Content = label;
        AutomationProperties.SetName(button, label);
    }

    void RefreshSpeechModelActions()
    {
        if (playSpeechSample is null || installSpeechModel is null) return;
        var model = speechManagedModel.SelectedItem as SpeechModelInfo;
        var active = model?.Id == controller.Settings.Speech.Model;
        installSpeechModel.IsEnabled = CanChangeSpeechModel(model, true);
        testSpeechModel.IsEnabled = !changingSpeechModel && model?.Installed == true &&
                                    (controller.IsReadingAloud || !controller.IsBusy);
        SetSpeechAction(testSpeechModel, controller.IsReadingAloud ? "Stop reading" : "Test voice");
        removeSpeechModel.IsEnabled = CanChangeSpeechModel(model, false);
        speechModelDetails.Text = model switch
        {
            null => "",
            { Installed: true, CanRemove: false } => "Installed · shared with the local speech service",
            { CanRemove: true } when active => "Selected for Read aloud and Kubo Note. Choose another voice model before removing it.",
            { Installed: true } => $"Installed · {model.Languages.Length} languages · {model.Voices.Length} voices",
            { CanRemove: true } => "Incomplete installation. Remove it, then download again.",
            _ => $"Available to download · {model.DownloadBytes / 1_000_000.0:0} MB"
        };
    }

    bool CanChangeSpeechModel(SpeechModelInfo? model, bool install) => model is not null && !changingSpeechModel &&
        (install ? model.CanInstall :
            model.CanRemove && model.Id != controller.Settings.Speech.Model && !controller.IsReadingAloud);

    async Task ChangeSpeechModel(bool install, SpeechModelInfo? selected = null)
    {
        var model = selected ?? speechManagedModel.SelectedItem as SpeechModelInfo;
        if (model is null || !CanChangeSpeechModel(model, install)) return;
        changingSpeechModel = true;
        speechModelMessage = install ? $"Downloading {model.Name}…" : $"Removing {model.Name}…";
        RefreshSpeechControls();
        UpdateModelActions();
        var settings = controller.Settings;
        try
        {
            using var api = new ApiClient(settings, TimeSpan.FromMinutes(11));
            speechCatalog = await api.ChangeSpeechModel(model.Id, install);
            controller.ForgetSpeechModelTest(settings.Endpoint, model.Id);
            speechCatalogEndpoint = settings.Endpoint;
            speechModelMessage = install ? $"{model.Name} is ready to select in Read aloud." : $"{model.Name} was removed.";
        }
        catch (Exception error) when (error is HttpRequestException or IOException or InvalidOperationException or
                                      ArgumentException or OperationCanceledException or System.Text.Json.JsonException)
        {
            speechModelMessage = error is InvalidOperationException ? error.Message : "Could not change the local speech model. Refresh to check its status.";
        }
        finally
        {
            changingSpeechModel = false;
            if (!closed)
            {
                RefreshSpeechControls();
                RefreshInstalledModels();
            }
        }
    }
}
