using System.Windows;
using System.Windows.Automation;
using System.Windows.Automation.Peers;
using System.Windows.Controls;
using System.Windows.Data;
using System.Windows.Media;
using System.Windows.Media.Effects;
using LocalDictation.App.Services;
using LocalDictation.Core;
using System.Windows.Threading;

namespace LocalDictation.App.Views;

public sealed partial class SettingsWindow
{
    readonly string bridgeProfile = PalaBridgeInstallation.Profile;
    const string NoteIntegrationLabel = "Enable Kubo Note";
    const string BridgeAutoStartLabel = "Auto-start Wi-Fi Bridge";
    const string NoteIntegrationHelp = "Enable Note settings and sync over USB or Bluetooth. Start the Wi-Fi Bridge to sync over Wi-Fi.";
    const string BridgeAutoStartHelp = "Start the Wi-Fi Bridge when you next open Local Dictation. Select Start above to run it now.";

    sealed record BridgeModelChoice(string? Id, string Label);

    sealed record NoteVoiceChoice(SpeechModelInfo? Model, string Voice, string Label);
    readonly ComboBox palaSpeechModel = new() { DisplayMemberPath = nameof(NoteVoiceChoice.Label) };
    bool updatingNoteSpeech;
    readonly TextBlock palaSettingsError = Ui.Text("", 12);
    readonly Expander palaAdvanced = new() { HorizontalContentAlignment = HorizontalAlignment.Stretch };
    ScrollViewer connectionsScroll = null!;
    Button startLocalService = null!;
    Button palaOpenSettings = null!, palaOpenBridgeSettings = null!;
    readonly ComboBox palaBridgeModel = new() { DisplayMemberPath = nameof(BridgeModelChoice.Label) };
    readonly System.Windows.Controls.Primitives.ToggleButton palaBridgeAutoStart = Ui.Switch(BridgeAutoStartLabel);
    readonly System.Windows.Controls.Primitives.ToggleButton palaIntegration = Ui.Switch(NoteIntegrationLabel);
    readonly TextBlock palaBridgeStatus = Ui.Text("", 12);
    readonly TextBlock palaBridgeError = Ui.Text("", 12);
    readonly TextBox palaBridgeAddress = new() { IsReadOnly = true, TextWrapping = TextWrapping.Wrap };
    readonly TextBlock palaBridgeContact = Ui.Text("", 12);
    const double PalaActivityBarHeight = 10;
    readonly TextBlock palaActivityText = Ui.Text("No sync in progress");
    readonly Grid palaActivityIndicator = new() { Height = PalaActivityBarHeight, Margin = new(0, 6, 0, 5) };
    readonly Border palaActivityTrack = new() { CornerRadius = new(PalaActivityBarHeight / 2), BorderThickness = new(1) };
    readonly ProgressBar palaActivityProgress = new()
    {
        Height = PalaActivityBarHeight, Background = Brushes.Transparent, BorderThickness = new(0),
        Visibility = Visibility.Collapsed
    };
    readonly DropShadowEffect palaActivityGlow = new() { BlurRadius = 12, ShadowDepth = 0, Opacity = 0.85 };
    readonly DispatcherTimer palaActivityPoll = new() { Interval = TimeSpan.FromMilliseconds(750) };
    readonly DispatcherTimer palaBridgePoll = new() { Interval = TimeSpan.FromSeconds(3) };
    Button palaStart = null!, palaRestart = null!, palaStop = null!;

    UIElement ConnectionsPage()
    {
        ConfigureAdvanced(serviceAdvanced);
        var page = new StackPanel { Margin = new(0, 8, 8, 0) };
        var service = new StackPanel();
        service.Children.Add(Ui.Text("Local speech service", 18, true));
        service.Children.Add(Ui.Row(Ui.Button("Reconnect", () => _ = Reconnect())));

        var advanced = new StackPanel();
        startLocalService = Ui.Button("Start local API", () => _ = controller.StartLocalApi());
        advanced.Children.Add(Ui.Row(startLocalService));
        Ui.Label(advanced, "Local service address", endpoint, "This on-device service runs transcription and speech synthesis and supplies the installed models.");
        serviceAdvanced.Content = Ui.SettingsGroup(advanced);
        service.Children.Add(serviceAdvanced);

        page.Children.Add(Section(service));
        page.Children.Add(PalaBridgeCard());
        connectionsScroll = new ScrollViewer
        {
            Content = page,
            VerticalScrollBarVisibility = ScrollBarVisibility.Auto,
            HorizontalScrollBarVisibility = ScrollBarVisibility.Disabled,
            MaxWidth = 880,
            HorizontalAlignment = HorizontalAlignment.Stretch
        };
        return connectionsScroll;
    }

    FrameworkElement PalaBridgeCard()
    {
        var group = new StackPanel();
        group.Children.Add(Ui.Text("Kubo Note", 18, true));
        ConfigureAdvanced(palaAdvanced);
        var advanced = new StackPanel();
        palaOpenSettings = Ui.Button("Open Note settings", () =>
        {
            palaSettingsError.Text = controller.OpenPalaNoteSettings() ? "" :
                "Note settings are unavailable. Check the Bridge runtime or reopen Local Dictation.";
            palaSettingsError.Visibility = palaSettingsError.Text.Length == 0 ? Visibility.Collapsed : Visibility.Visible;
        });
        palaOpenSettings.SetResourceReference(FrameworkElement.StyleProperty, "Md3OutlinedButton");
        ToolTipService.SetShowOnDisabled(palaOpenSettings, true);
        AutomationProperties.SetHelpText(palaOpenSettings,
            $"Turn on {NoteIntegrationLabel} to open Note settings and pairing in your browser.");
        palaOpenBridgeSettings = Ui.Button("Open Bridge settings", OpenBridgePreferences);
        palaOpenBridgeSettings.SetResourceReference(FrameworkElement.StyleProperty, "Md3OutlinedButton");
        AutomationProperties.SetHelpText(palaOpenBridgeSettings,
            "Go to this computer's Bridge settings in Local Dictation.");
        var settingsActions = new WrapPanel();
        settingsActions.Children.Add(palaOpenSettings);
        settingsActions.Children.Add(palaOpenBridgeSettings);
        palaTranscriptButton = Ui.Button("Note transcripts", ShowNoteTranscripts);
        settingsActions.Children.Add(palaTranscriptButton);
        group.Children.Add(settingsActions);
        AddGoogleReconnectNotice(group);
        advanced.Children.Add(Ui.SwitchRow(NoteIntegrationLabel, palaIntegration, NoteIntegrationHelp));
        palaSettingsError.SetResourceReference(TextBlock.ForegroundProperty, "Warning");
        palaSettingsError.Visibility = Visibility.Collapsed;
        group.Children.Add(palaSettingsError);
        Ui.Label(advanced, "Note transcription model", palaBridgeModel, "Choose the Dictation model or one of the installed models that supports Slovak.");
        Ui.Label(group, "Kubo Note voice", palaSpeechModel,
            "Shared with Read aloud. Set the speed or play a sample there. Install voices in Models.");
        palaSpeechModel.SelectionChanged += (_, _) =>
        {
            if (loading || updatingNoteSpeech || palaSpeechModel.SelectedItem is not NoteVoiceChoice choice) return;
            if (choice.Model is not { } model || speechCatalogEndpoint != controller.Settings.Endpoint)
            {
                RefreshNoteSpeechModel();
                return;
            }
            var saved = controller.Settings.Speech;
            SaveSpeechPreferences(model, saved.Language, choice.Voice, saved.Speed);
        };
        AddKuboControls(advanced);

        var bridgeHeader = new Grid { Margin = new(0, 16, 0, 0) };
        bridgeHeader.ColumnDefinitions.Add(new() { Width = GridLength.Auto });
        bridgeHeader.ColumnDefinitions.Add(new());
        var bridgeHeading = Ui.Text("Bridge", 16, true);
        bridgeHeading.Margin = new(0, 0, 12, 0);
        bridgeHeading.VerticalAlignment = VerticalAlignment.Center;
        bridgeHeader.Children.Add(bridgeHeading);
        palaBridgeStatus.Margin = new(0);
        palaBridgeStatus.VerticalAlignment = VerticalAlignment.Center;
        palaBridgeStatus.TextAlignment = TextAlignment.Right;
        palaBridgeStatus.SetResourceReference(TextBlock.ForegroundProperty, "Muted");
        Grid.SetColumn(palaBridgeStatus, 1);
        bridgeHeader.Children.Add(palaBridgeStatus);
        group.Children.Add(bridgeHeader);
        Ui.Label(advanced, "Bridge address", palaBridgeAddress,
            "The stable address of this paired Bridge. HTTPS addresses above follow the approved network.");
        palaBridgeContact.SetResourceReference(TextBlock.ForegroundProperty, "Muted");
        palaBridgeContact.ToolTip = "Time of the latest authenticated HTTPS request received by this Bridge.";
        advanced.Children.Add(palaBridgeContact);
        palaStart = Ui.Button("Start", () =>
        {
            controller.PalaBridge.Start();
            RefreshPalaBridgeStatus();
        });
        palaRestart = Ui.Button("Restart", () => _ = StopPalaBridge(true));
        palaStop = Ui.Button("Stop", () => _ = StopPalaBridge(false));
        AutomationProperties.SetName(palaStart, "Start Bridge");
        AutomationProperties.SetName(palaRestart, "Restart Bridge");
        AutomationProperties.SetName(palaStop, "Stop Bridge");
        var actions = new WrapPanel();
        actions.Children.Add(palaStart);
        actions.Children.Add(palaRestart);
        actions.Children.Add(palaStop);
        group.Children.Add(actions);
        advanced.Children.Add(Ui.SwitchRow(BridgeAutoStartLabel, palaBridgeAutoStart, BridgeAutoStartHelp));

        palaBridgeError.SetResourceReference(TextBlock.ForegroundProperty, "Warning");
        group.Children.Add(palaBridgeError);
        group.Children.Add(BridgeActivityIndicator());
        palaActivityText.Margin = new(0);
        palaActivityText.TextAlignment = TextAlignment.Right;
        AutomationProperties.SetLiveSetting(palaActivityText, AutomationLiveSetting.Polite);
        group.Children.Add(palaActivityText);
        AddBridgePreferences(advanced);
        palaAdvanced.Content = Ui.SettingsGroup(advanced);
        // The Advanced group already reserves its own help column.
        Ui.SettingsGroup(group);
        group.Children.Add(palaAdvanced);

        palaIntegration.Checked += (_, _) => SavePalaBridgeSettings();
        palaIntegration.Unchecked += (_, _) => SavePalaBridgeSettings();
        palaBridgeModel.SelectionChanged += (_, _) => SavePalaBridgeSettings();
        palaBridgeAutoStart.Checked += (_, _) => SavePalaBridgeSettings();
        palaBridgeAutoStart.Unchecked += (_, _) => SavePalaBridgeSettings();
        palaBridgePoll.Tick += (_, _) => RefreshPalaBridgeStatus();
        palaActivityPoll.Tick += (_, _) => RefreshPalaActivity();
        return Ui.Card(group);
    }

    FrameworkElement BridgeActivityIndicator()
    {
        palaActivityTrack.SetResourceReference(Border.BackgroundProperty, "SurfaceContainerHigh");
        palaActivityTrack.SetResourceReference(Border.BorderBrushProperty, "Border");
        palaActivityIndicator.Children.Add(palaActivityTrack);

        AutomationProperties.SetName(palaActivityProgress, "Bridge activity");
        palaActivityProgress.SetResourceReference(FrameworkElement.StyleProperty, "MaterialDesignLinearProgressBar");
        palaActivityProgress.SetResourceReference(Control.ForegroundProperty, "Accent");
        BindingOperations.SetBinding(palaActivityGlow, DropShadowEffect.ColorProperty,
            new Binding("Foreground.Color") { Source = palaActivityProgress });
        palaActivityIndicator.Children.Add(palaActivityProgress);
        return palaActivityIndicator;
    }

    async Task StopPalaBridge(bool restart)
    {
        var stopped = controller.PalaBridge.StopAsync(restart);
        RefreshPalaBridgeStatus();
        await stopped;
        if (!closed) RefreshPalaBridgeStatus();
    }

    void RefreshPalaActivity()
    {
        var active = PalaBridgeActivity.ReadCurrent();
        var idle = controller.Settings.PalaIntegrationEnabled ? "No sync in progress" : "Sync is off";
        ApplyPalaActivity(active ?? idle, active != null, SystemParameters.ClientAreaAnimation);
    }

    void ApplyPalaActivity(string text, bool busy, bool animationsEnabled)
    {
        if (palaActivityText.Text != text)
        {
            palaActivityText.Text = text;
            UIElementAutomationPeer.FromElement(palaActivityText)?.RaiseAutomationEvent(AutomationEvents.LiveRegionChanged);
        }
        var animate = busy && animationsEnabled;
        var staticHighlight = busy && !animationsEnabled;
        var outline = new Thickness(staticHighlight ? 2 : 1);
        if (palaActivityTrack.BorderThickness != outline)
        {
            palaActivityTrack.BorderThickness = outline;
            palaActivityTrack.SetResourceReference(Border.BorderBrushProperty, staticHighlight ? "Accent" : "Border");
        }
        palaActivityProgress.IsIndeterminate = animate;
        palaActivityProgress.Effect = animate && !SystemParameters.HighContrast ? palaActivityGlow : null;
        palaActivityProgress.Visibility = animate ? Visibility.Visible : Visibility.Collapsed;
    }

    void RefreshPalaBridgeStatus()
    {
        RefreshGoogleReconnect();
        if (!bridgePreferencesRequested) _ = LoadBridgePreferences();
        ApplyPalaBridgeStatus(controller.PalaBridge.ReadStatus());
    }

    void ApplyPalaBridgeStatus(PalaBridgeController.Status status)
    {
        palaBridgeStatus.Text = status.IsStandalone && status.HttpsStatus is { } https
            ? $"{https} · Standalone"
            : status.HttpsStatus ?? status.Summary;
        palaBridgeStatus.ToolTip = status.LastContact is { } seen
            ? $"{status.Summary}\nLast HTTPS contact {seen.ToLocalTime():g}"
            : status.HttpsStatus is not null && status.Summary != status.HttpsStatus ? status.Summary : null;
        palaBridgeAddress.Text = PalaBridgePreferences.ReadAddress(bridgeProfile) ?? status.HttpsStatus ?? "Available after pairing.";
        palaBridgeContact.Text = status.LastContact is { } contact
            ? $"Last authenticated HTTPS contact {contact.ToLocalTime():g}"
            : "Awaiting authenticated HTTPS contact.";
        var primary = controller.Models.FirstOrDefault(model => model.Id == controller.Settings.PrimaryModel);
        var modelWarning = controller.Settings.PalaBridgeModel == "" && primary is { } &&
            (!primary.Installed || !primary.Compatible || !primary.Languages.Contains("sk"))
            ? "The selected Dictation model is unavailable or does not support Slovak." : null;
        palaBridgeError.Text = string.Join(" ", new[] { status.Error, modelWarning }.OfType<string>());
        palaBridgeError.Visibility = palaBridgeError.Text.Length == 0 ? Visibility.Collapsed : Visibility.Visible;
        palaStart.IsEnabled = status.CanStart;
        palaRestart.IsEnabled = palaStop.IsEnabled = status.CanStop;
    }

    void RefreshNoteSpeechModel()
    {
        var settings = controller.Settings;
        var saved = settings.Speech;
        var choices = new List<NoteVoiceChoice>();
        if (speechCatalogEndpoint == settings.Endpoint)
        {
            foreach (var model in speechCatalog.Where(m => m.Installed && m.Languages.Contains("sk") &&
                                                        m.Id is ("piper-lili" or "supertonic-3")))
            {
                foreach (var voice in model.Voices)
                {
                    var name = model.Id == "supertonic-3" ? WithSupertonicVoiceLabel(voice).Name : voice.Name;
                    choices.Add(new(model, voice.Id, $"{name} · {model.Name}"));
                }
            }
        }
        var selected = choices.FirstOrDefault(c => c.Model?.Id == saved.Model && c.Voice == saved.Voice);
        if (selected is null)
        {
            selected = new(null, saved.Voice, $"{saved.Voice} · {saved.Model} · unavailable");
            choices.Add(selected);
        }
        updatingNoteSpeech = true;
        try
        {
            if (palaSpeechModel.ItemsSource is not IEnumerable<NoteVoiceChoice> old || !old.SequenceEqual(choices))
                palaSpeechModel.ItemsSource = choices;
            palaSpeechModel.SelectedItem = selected;
            palaSpeechModel.IsEnabled = choices.Any(choice => choice.Model is not null) && !changingSpeechModel;
        }
        finally { updatingNoteSpeech = false; }
    }

    void RefreshPalaBridgeSettings()
    {
        var settings = controller.Settings;
        palaIntegration.IsChecked = settings.PalaIntegrationEnabled;
        palaOpenSettings.IsEnabled = settings.PalaIntegrationEnabled;
        palaOpenSettings.ToolTip = settings.PalaIntegrationEnabled ? null : $"Turn on {NoteIntegrationLabel} under Advanced to open Note settings.";
        if (!settings.PalaIntegrationEnabled) palaSettingsError.Visibility = Visibility.Collapsed;

        var legacy = controller.PalaBridge.ProfileModel;
        var models = new List<BridgeModelChoice>
        {
            new(null, legacy == null ? "Use paired Bridge profile" : $"Use paired Bridge profile · {legacy}"),
            new("", "Use Local Dictation model")
        };
        models.AddRange(controller.Models
            .Where(model => model.Installed && model.Compatible && model.Languages.Contains("sk"))
            .Select(model => new BridgeModelChoice(model.Id, model.Label)));
        if (settings.PalaBridgeModel is { Length: > 0 } saved && models.All(model => model.Id != saved))
            models.Add(new(saved, $"{saved} · unavailable"));
        if (palaBridgeModel.ItemsSource is not IEnumerable<BridgeModelChoice> previous || !models.SequenceEqual(previous))
            palaBridgeModel.ItemsSource = models;
        palaBridgeModel.SelectedItem = models.First(model => model.Id == settings.PalaBridgeModel);
        palaBridgeAutoStart.IsChecked = settings.PalaBridgeAutoStart;
        palaBridgeAutoStart.IsEnabled = settings.PalaIntegrationEnabled;
        RefreshNoteSpeechModel();
        RefreshKuboSelections();
        if (navigation.SelectedIndex == (int)MainSection.Connections) RefreshPalaBridgeStatus();
    }

    void SavePalaBridgeSettings()
    {
        if (loading || palaBridgeModel.SelectedItem is not BridgeModelChoice model) return;
        var settings = Snapshot();
        settings.PalaIntegrationEnabled = palaIntegration.IsChecked == true;
        settings.PalaBridgeAutoStart = palaBridgeAutoStart.IsChecked == true;
        settings.PalaBridgeModel = model.Id;
        if (!Persist(settings)) Refresh();
    }
}
