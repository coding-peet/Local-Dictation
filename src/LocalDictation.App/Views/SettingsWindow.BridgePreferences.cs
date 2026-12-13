using System.ComponentModel;
using System.IO;
using System.Text.Json;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using LocalDictation.App.Services;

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
    readonly TextBlock palaTasksStatus = Ui.Text("", 12);
    readonly TextBlock palaCalendarStatus = Ui.Text("", 12);
    readonly TextBlock palaWorkspaceStatus = Ui.Text("", 12);
    readonly TextBlock bridgePreferencesStatus = Ui.Text("", 12);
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
        var actions = new WrapPanel();
        actions.Children.Add(Ui.Button("Save delivery settings", () => _ = SaveBridgeDelivery()));
        actions.Children.Add(Ui.Button("Check Codex sign-in", () => _ = RunBridgePreferenceAction(async () =>
        {
            await PalaBridgePreferences.CheckCodex();
            return "Codex sign-in verified.";
        })));
        bridgePreferencesFields.Children.Add(actions);
        var googleActions = new StackPanel { HorizontalAlignment = HorizontalAlignment.Left };
        googleActions.Children.Add(Ui.Button("Sign in to Google Tasks",
            () => _ = SignInToBridgeGoogle("tasks", "Google Tasks")));
        googleActions.Children.Add(Ui.Button("Sign in to Google Calendar",
            () => _ = SignInToBridgeGoogle("calendar", "Google Calendar")));
        googleActions.Children.Add(Ui.Button("Sign in for Saved items and Agenda",
            () => _ = SignInToBridgeGoogle("workspace", "Saved items and Agenda")));
        googleActions.Children.Add(Ui.Button("Check Google sign-in", () => _ = RunBridgePreferenceAction(async () =>
        {
            await Task.WhenAll(
                CheckProviderStatus(palaTasksStatus, "Google Tasks", () => PalaBridgePreferences.CheckGoogleSignIn("tasks")),
                CheckProviderStatus(palaCalendarStatus, "Google Calendar", () => PalaBridgePreferences.CheckGoogleSignIn("calendar")),
                CheckProviderStatus(palaWorkspaceStatus, "Saved items and Agenda", PalaBridgePreferences.CheckWorkspaceSignIn));
            return "";
        }, "Checking Google sign-in…")));
        bridgePreferencesFields.Children.Add(googleActions);
        foreach (var status in new[] { palaTasksStatus, palaCalendarStatus, palaWorkspaceStatus })
        {
            AutomationProperties.SetLiveSetting(status, AutomationLiveSetting.Polite);
            bridgePreferencesFields.Children.Add(status);
        }
        bridgePreferencesSection.Children.Add(bridgePreferencesFields);

        AutomationProperties.SetLiveSetting(bridgePreferencesStatus, AutomationLiveSetting.Polite);
        bridgePreferencesSection.Children.Add(bridgePreferencesStatus);
        reloadBridgePreferences = Ui.Button("Retry loading Bridge settings", () => _ = LoadBridgePreferences());
        reloadBridgePreferences.Visibility = Visibility.Collapsed;
        bridgePreferencesSection.Children.Add(reloadBridgePreferences);
        group.Children.Add(bridgePreferencesSection);
    }

    void OpenBridgePreferences()
    {
        palaAdvanced.IsExpanded = true;
        if (!bridgePreferencesRequested) _ = LoadBridgePreferences();
        Dispatcher.InvokeAsync(() =>
        {
            if (!palaAdvanced.IsExpanded) return;
            connectionsScroll.UpdateLayout();
            bridgePreferencesHeading.Focus();
            var heading = bridgePreferencesHeading.TranslatePoint(new Point(), connectionsScroll);
            connectionsScroll.ScrollToVerticalOffset(connectionsScroll.VerticalOffset + heading.Y - 12);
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
        string tasks = delivery.TasksLoginConfigured ? "configured" : "required";
        string calendar = delivery.CalendarLoginConfigured ? "configured" : "required";
        palaTasksStatus.Text = $"Google Tasks sign-in {tasks}.";
        palaCalendarStatus.Text = $"Google Calendar sign-in {calendar}.";
        palaWorkspaceStatus.Text = delivery.WorkspaceLoginConfigured
            ? "Saved items and Agenda sign-in configured." : "Saved items and Agenda sign-in required.";
    }

    async Task CheckProviderStatus(TextBlock field, string name, Func<Task<PalaBridgePreferences.GoogleSignInCheck>> check)
    {
        field.Text = $"Checking {name}…";
        try
        {
            var result = await check();
            if (!closed) field.Text = result.Status;
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or Win32Exception or
                                     JsonException or InvalidOperationException)
        {
            if (!closed) field.Text = $"{name} check failed. {error.Message}";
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
        var result = await PalaBridgePreferences.SignInToGoogle(provider);
        if (!closed)
        {
            DisplayBridgeProviderStatus(result.Processing ?? throw new IOException("Bridge sign-in settings could not be read back."));
            if (result.WorkspaceStatus != null) palaWorkspaceStatus.Text = result.WorkspaceStatus;
        }
        return $"{name} sign-in completed.";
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
                bridgePreferencesFields.IsEnabled = savedBridgePreferences is not null;
                reloadBridgePreferences.Visibility = savedBridgePreferences is null ? Visibility.Visible : Visibility.Collapsed;
            }
        }
    }
}
