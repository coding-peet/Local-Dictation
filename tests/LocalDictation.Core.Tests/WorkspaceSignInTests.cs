using System.Text.Json;
using Xunit;
using LocalDictation.App.Services;

namespace LocalDictation.Core.Tests;

public class WorkspaceSignInTests
{
    static readonly JsonSerializerOptions Options = new(JsonSerializerDefaults.Web);

    [Fact]
    public void NormalSettingsDistinguishWorkspaceGrantFromDeliveryGrants()
    {
        var settings = JsonSerializer.Deserialize<PalaBridgePreferences.Snapshot>("""
            {"processing":{"mode":"transcribe","tasksLoginConfigured":true,"calendarLoginConfigured":true,"workspaceLoginConfigured":false}}
            """, Options)!;
        Assert.True(settings.Processing!.TasksLoginConfigured);
        Assert.True(settings.Processing.CalendarLoginConfigured);
        Assert.False(settings.Processing.WorkspaceLoginConfigured);
    }

    [Fact]
    public void SuccessfulEnrollmentReturnsVerifiedWorkspaceRead()
    {
        var settings = JsonSerializer.Deserialize<PalaBridgePreferences.Snapshot>("""
            {"workspaceStatus":"Saved items and Agenda access verified.","processing":{"workspaceLoginConfigured":true}}
            """, Options)!;
        Assert.True(settings.Processing!.WorkspaceLoginConfigured);
        Assert.Equal("Saved items and Agenda access verified.", settings.WorkspaceStatus);
    }
}
