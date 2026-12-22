using System.ComponentModel;
using System.IO;
using System.Text.Json;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using LocalDictation.App.Services;
using MaterialDesignThemes.Wpf;

namespace LocalDictation.App.Views;

public sealed partial class SettingsWindow
{
    readonly StackPanel bridgePreferencesSection = new();
    readonly TextBlock bridgePreferencesHeading = Ui.Text("Bridge settings", 16, true);
    readonly StackPanel bridgePreferencesFields = new();
    readonly TextBox palaBridgeName = new() { MaxLength = 24 };
    readonly TextBox palaWeatherLocation = new() { MaxLength = 120 };
    readonly ComboBox palaHolidayCountry = new() { SelectedValuePath = "Tag" };
    readonly System.Windows.Controls.Primitives.ToggleButton palaDelivery = Ui.Switch("Deliver transcripts");
    readonly StackPanel palaDeliveryTargets = new();
    readonly TextBox palaTasksList = new() { MaxLength = 120 };
    readonly TextBox palaCalendarId = new() { MaxLength = 240 };
    readonly Dictionary<PackIcon, Button> signInButtons = new();
    readonly PackIcon palaCodexStatus = new();
    readonly PackIcon palaTasksStatus = new();
    readonly PackIcon palaCalendarStatus = new();
    readonly PackIcon palaWorkspaceStatus = new();
    readonly TextBlock bridgePreferencesStatus = Ui.Text("", 12);
    readonly StackPanel googleReconnectNotice = new() { Visibility = Visibility.Collapsed };
    readonly TextBlock googleReconnectMessage = Ui.Text("", 12, true);
    Button googleTasksSignIn = null!, googleCalendarSignIn = null!, googleWorkspaceSignIn = null!;
    PalaBridgePreferences.GoogleReconnect googleReconnect = new(false, false, false);
    Button reloadBridgePreferences = null!;
    PalaBridgePreferences.Bridge? savedBridgePreferences;
    bool bridgePreferencesRequested;
    bool editingBridgePreferences;

    void AddBridgePreferences(StackPanel group)
    {
        bridgePreferencesHeading.Focusable = true;
        System.Windows.Input.KeyboardNavigation.SetIsTabStop(bridgePreferencesHeading, false);
        bridgePreferencesSection.Children.Add(bridgePreferencesHeading);
        bridgePreferencesFields.IsEnabled = false;
        Ui.Label(bridgePreferencesFields, "Bridge name", palaBridgeName,
            "The computer name shown when you pair a Note.");
        Ui.Label(bridgePreferencesFields, "Weather location", palaWeatherLocation,
            "Use a city and optional country code, such as Trnava, SK. Leave blank to disable the forecast.");
        palaHolidayCountry.Items.Add(new ComboBoxItem { Content = "Slovakia", Tag = "SK" });
        palaHolidayCountry.Items.Add(new ComboBoxItem { Content = "Czechia", Tag = "CZ" });
        Ui.Label(bridgePreferencesFields, "Holiday country", palaHolidayCountry,
            "Use this country's public holidays on the Note.");
        bridgePreferencesFields.Children.Add(Ui.Button("Save Bridge settings", () => _ = SaveBridgePreferences()));

        bridgePreferencesFields.Children.Add(Ui.SwitchRow("Deliver transcripts", palaDelivery,
            "Send saved transcripts to the configured destination. Local transcription and the archive remain available."));
        Ui.Label(palaDeliveryTargets, "Default Google Tasks list", palaTasksList);
        Ui.Label(palaDeliveryTargets, "Google Calendar ID", palaCalendarId,
            "Use primary for your primary calendar.");
        palaDelivery.Checked += (_, _) => ShowBridgeDeliveryTargets();
        palaDelivery.Unchecked += (_, _) => ShowBridgeDeliveryTargets();
        bridgePreferencesFields.Children.Add(palaDeliveryTargets);
        ShowBridgeDeliveryTargets();
        bridgePreferencesFields.Children.Add(Ui.Button("Save delivery settings", () => _ = SaveBridgeDelivery()));
        var signInActions = new Grid { HorizontalAlignment = HorizontalAlignment.Left };
        signInActions.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });
        signInActions.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });
        googleTasksSignIn = Ui.Button("Sign in to Google Tasks",
            () => _ = SignInToBridgeGoogle("tasks", "Google Tasks"));
        googleCalendarSignIn = Ui.Button("Sign in to Google Calendar",
            () => _ = SignInToBridgeGoogle("calendar", "Google Calendar"));
        googleWorkspaceSignIn = Ui.Button("Sign in for Saved items and Agenda",
            () => _ = SignInToBridgeGoogle("workspace", "Saved items and Agenda"));
        AddProvider(Ui.Button("Check Codex sign-in", () => _ = CheckCodexStatus()), palaCodexStatus);
        AddProvider(googleTasksSignIn, palaTasksStatus);
        AddProvider(googleCalendarSignIn, palaCalendarStatus);
        AddProvider(googleWorkspaceSignIn, palaWorkspaceStatus);
        bridgePreferencesFields.Children.Add(signInActions);
        bridgePreferencesFields.Children.Add(Ui.Button("Check Google sign-in", () => _ = RunBridgePreferenceAction(async () =>
        {
            await Task.WhenAll(
                CheckProviderStatus(palaTasksStatus, "Google Tasks", () => PalaBridgePreferences.CheckGoogleSignIn("tasks")),
                CheckProviderStatus(palaCalendarStatus, "Google Calendar", () => PalaBridgePreferences.CheckGoogleSignIn("calendar")),
                CheckProviderStatus(palaWorkspaceStatus, "Saved items and Agenda", PalaBridgePreferences.CheckWorkspaceSignIn));
            return "";
        }, "")));

        void AddProvider(Button button, PackIcon status)
        {
            var row = signInActions.RowDefinitions.Count;
            signInActions.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
            Grid.SetRow(button, row);
            Grid.SetRow(status, row);
            Grid.SetColumn(status, 1);
            status.Width = status.Height = 22;
            status.VerticalAlignment = VerticalAlignment.Center;
            status.Margin = new Thickness(0, 0, 8, 0);
            ToolTipService.SetShowOnDisabled(status, true);
            AutomationProperties.SetLiveSetting(status, AutomationLiveSetting.Polite);
            signInButtons.Add(status, button);
            signInActions.Children.Add(button);
            signInActions.Children.Add(status);
            SetSignInStatus(status, PackIconKind.ClockOutline, "Loading sign-in status…");
        }
        bridgePreferencesSection.Children.Add(bridgePreferencesFields);

        AutomationProperties.SetLiveSetting(bridgePreferencesStatus, AutomationLiveSetting.Polite);
        bridgePreferencesSection.Children.Add(bridgePreferencesStatus);
        reloadBridgePreferences = Ui.Button("Retry loading Bridge settings", () => _ = LoadBridgePreferences());
        reloadBridgePreferences.Visibility = Visibility.Collapsed;
        bridgePreferencesSection.Children.Add(reloadBridgePreferences);
        group.Children.Add(bridgePreferencesSection);
    }

    void AddGoogleReconnectNotice(StackPanel group)
    {
        googleReconnectMessage.SetResourceReference(TextBlock.ForegroundProperty, "Warning");
        AutomationProperties.SetLiveSetting(googleReconnectMessage, AutomationLiveSetting.Polite);
        googleReconnectNotice.Children.Add(googleReconnectMessage);
        googleReconnectNotice.Children.Add(Ui.Row(Ui.Button("Open Google sign-in", () =>
            RevealBridgePreference(googleReconnect.Tasks ? googleTasksSignIn :
                googleReconnect.Calendar ? googleCalendarSignIn : googleWorkspaceSignIn))));
        group.Children.Add(googleReconnectNotice);
    }

    void RefreshGoogleReconnect()
    {
        var current = PalaBridgePreferences.ReadGoogleReconnect(bridgeProfile);
        var services = new List<string>();
        Update(palaTasksStatus, "Google Tasks", current.Tasks, googleReconnect.Tasks);
        Update(palaCalendarStatus, "Google Calendar", current.Calendar, googleReconnect.Calendar);
        Update(palaWorkspaceStatus, "Saved items and Agenda", current.Workspace, googleReconnect.Workspace);
        googleReconnect = current;
        googleReconnectMessage.Text = services.Count > 0 ? $"Sign in again for {string.Join(", ", services)}." : "";
        googleReconnectNotice.Visibility = services.Count > 0 ? Visibility.Visible : Visibility.Collapsed;

        void Update(PackIcon status, string name, bool required, bool wasRequired)
        {
            if (required) services.Add(name);
            if (editingBridgePreferences && status.Kind == PackIconKind.ClockOutline) return;
            if (required)
                SetSignInStatus(status, PackIconKind.CloseCircle, $"{name} needs a new sign-in.");
            else if (wasRequired && status.Kind == PackIconKind.CloseCircle)
                SetSignInStatus(status, PackIconKind.HelpCircleOutline, $"Check {name} sign-in.");
        }
    }

    void OpenBridgePreferences() => RevealBridgePreference(bridgePreferencesHeading);

    void RevealBridgePreference(FrameworkElement target)
    {
        palaAdvanced.IsExpanded = true;
        if (!bridgePreferencesRequested) _ = LoadBridgePreferences();
        Dispatcher.InvokeAsync(() =>
        {
            if (!palaAdvanced.IsExpanded) return;
            connectionsScroll.UpdateLayout();
            var field = target.IsEnabled ? target : bridgePreferencesHeading;
            field.Focus();
            var position = field.TranslatePoint(new Point(), connectionsScroll);
            connectionsScroll.ScrollToVerticalOffset(connectionsScroll.VerticalOffset + position.Y - 12);
        }, System.Windows.Threading.DispatcherPriority.Loaded);
    }

    void ShowBridgeDeliveryTargets() => palaDeliveryTargets.Visibility =
        palaDelivery.IsChecked == true ? Visibility.Visible : Visibility.Collapsed;

    Task LoadBridgePreferences()
    {
        bridgePreferencesRequested = true;
        return RunBridgePreferenceAction(async () =>
        {
            var snapshot = await PalaBridgePreferences.Read();
            if (closed) return "";
            DisplayBridgePreferences(snapshot.Bridge ?? throw new IOException("Bridge preferences are unavailable."));
            DisplayBridgeDelivery(snapshot.Processing ?? throw new IOException("Bridge delivery settings are unavailable."));
            // Check local CLI state once on load. The periodic Bridge poll must
            // never start a CLI process or hold up the Google controls.
            _ = CheckCodexStatus();
            return "";
        });
    }

    void DisplayBridgePreferences(PalaBridgePreferences.Bridge bridge)
    {
        savedBridgePreferences = bridge;
        palaBridgeName.Text = bridge.Name;
        palaWeatherLocation.Text = bridge.WeatherLocation;
        palaHolidayCountry.SelectedValue = bridge.HolidayCountry;
    }

    void DisplayBridgeDelivery(PalaBridgePreferences.Processing delivery)
    {
        palaDelivery.IsChecked = delivery.Mode == "kubo";
        palaTasksList.Text = delivery.TaskList;
        palaCalendarId.Text = delivery.CalendarId;
        DisplayBridgeProviderStatus(delivery);
    }

    void DisplayBridgeProviderStatus(PalaBridgePreferences.Processing delivery)
    {
        Status(palaTasksStatus, "Google Tasks", delivery.TasksLoginConfigured);
        Status(palaCalendarStatus, "Google Calendar", delivery.CalendarLoginConfigured);
        Status(palaWorkspaceStatus, "Saved items and Agenda", delivery.WorkspaceLoginConfigured);

        void Status(PackIcon field, string name, bool saved)
        {
            if (!saved) SetSignInStatus(field, PackIconKind.CloseCircle, $"{name} sign-in required.");
            else if (field.Kind == PackIconKind.ClockOutline)
                SetSignInStatus(field, PackIconKind.CheckCircleOutline,
                    $"{name} sign-in saved. Use Check Google sign-in to verify access.");
        }
    }

    void SetSignInStatus(PackIcon field, PackIconKind kind, string detail)
    {
        field.Kind = kind;
        field.SetResourceReference(Control.ForegroundProperty, kind switch
        {
            PackIconKind.CheckCircle => "Success",
            PackIconKind.CloseCircle => "Warning",
            PackIconKind.ClockOutline => "Accent",
            _ => "Muted"
        });
        field.ToolTip = detail;
        AutomationProperties.SetName(field, detail);
        var button = signInButtons[field];
        AutomationProperties.SetHelpText(button, detail);
        AutomationProperties.SetItemStatus(button, detail);
    }

    void ShowSignInCheck(PackIcon field, bool? verified, string detail)
    {
        SetSignInStatus(field, verified switch
        {
            true => PackIconKind.CheckCircle,
            false => PackIconKind.CloseCircle,
            null => PackIconKind.HelpCircleOutline
        }, detail);
    }

    bool checkingCodexSignIn;

    async Task CheckCodexStatus()
    {
        if (closed || checkingCodexSignIn) return;
        checkingCodexSignIn = true;
        var button = signInButtons[palaCodexStatus];
        button.IsEnabled = false;
        try
        {
            await CheckProviderStatus(palaCodexStatus, "Codex", PalaBridgePreferences.CheckCodex);
        }
        finally
        {
            checkingCodexSignIn = false;
            if (!closed) button.IsEnabled = true;
        }
    }

    async Task CheckProviderStatus(PackIcon field, string name, Func<Task<PalaBridgePreferences.SignInCheck>> check)
    {
        SetSignInStatus(field, PackIconKind.ClockOutline, $"Checking {name}…");
        try
        {
            var result = await check();
            if (!closed) ShowSignInCheck(field, result.Verified, result.Status);
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or Win32Exception or
                                     JsonException or InvalidOperationException)
        {
            if (!closed) ShowSignInCheck(field, null, $"{name} check failed. {error.Message}");
        }
    }

    Task SaveBridgePreferences() => RunBridgePreferenceAction(async () =>
    {
        var saved = savedBridgePreferences ?? throw new IOException("Load Bridge settings first.");
        var changes = new Dictionary<string, string>();
        if (palaBridgeName.Text != saved.Name) changes["name"] = palaBridgeName.Text;
        if (palaWeatherLocation.Text != saved.WeatherLocation) changes["weatherLocation"] = palaWeatherLocation.Text;
        if (palaHolidayCountry.SelectedValue is string country && country != saved.HolidayCountry)
            changes["holidayCountry"] = country;
        var result = await PalaBridgePreferences.SaveBridge(changes);
        if (!closed) DisplayBridgePreferences(result.Bridge ?? throw new IOException("Bridge settings could not be read back."));
        return "Bridge settings saved.";
    });

    Task SaveBridgeDelivery() => RunBridgePreferenceAction(async () =>
    {
        var result = await PalaBridgePreferences.SaveProcessing(palaDelivery.IsChecked == true ? "kubo" : "transcribe",
            palaTasksList.Text.Trim(), palaCalendarId.Text.Trim());
        if (!closed) DisplayBridgeDelivery(result.Processing ?? throw new IOException("Delivery settings could not be read back."));
        return "Delivery settings saved.";
    });

    Task SignInToBridgeGoogle(string provider, string name) => RunBridgePreferenceAction(async () =>
    {
        var field = provider switch
        {
            "tasks" => palaTasksStatus,
            "calendar" => palaCalendarStatus,
            "workspace" => palaWorkspaceStatus,
            _ => throw new InvalidOperationException("Unknown Google service.")
        };
        SetSignInStatus(field, PackIconKind.ClockOutline, $"Complete {name} sign-in in your browser…");
        try
        {
            var result = await PalaBridgePreferences.SignInToGoogle(provider);
            if (closed) return "";
            bridgePreferencesStatus.Text = "";
            // Workspace verifies the selected list and Agenda before saving its grant.
            if (provider == "workspace" && result.WorkspaceStatus is { } verified)
                ShowSignInCheck(field, true, verified);
            else if (provider == "workspace")
                await CheckProviderStatus(field, name, PalaBridgePreferences.CheckWorkspaceSignIn);
            else
                await CheckProviderStatus(field, name, () => PalaBridgePreferences.CheckGoogleSignIn(provider));
        }
        catch
        {
            if (!closed) ShowSignInCheck(field, null, $"{name} sign-in did not finish. Check Google sign-in.");
            throw;
        }
        return "";
    }, $"Complete {name} sign-in in your browser…");

    async Task RunBridgePreferenceAction(Func<Task<string>> action, string? workingMessage = null)
    {
        if (editingBridgePreferences || closed) return;
        editingBridgePreferences = true;
        bridgePreferencesFields.IsEnabled = false;
        reloadBridgePreferences.Visibility = Visibility.Collapsed;
        bridgePreferencesStatus.Text = workingMessage ?? (savedBridgePreferences is null ? "Loading Bridge settings…" : "Working…");
        try
        {
            var message = await action();
            if (!closed) bridgePreferencesStatus.Text = message;
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or Win32Exception or
                                     JsonException or InvalidOperationException)
        {
            if (!closed) bridgePreferencesStatus.Text = error.Message;
        }
        finally
        {
            editingBridgePreferences = false;
            if (!closed)
            {
                RefreshGoogleReconnect();
                bridgePreferencesFields.IsEnabled = savedBridgePreferences is not null;
                reloadBridgePreferences.Visibility = savedBridgePreferences is null ? Visibility.Visible : Visibility.Collapsed;
            }
        }
    }
}
