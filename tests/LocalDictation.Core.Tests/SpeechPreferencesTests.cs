using System.Net;
using System.Text.Json;
using LocalDictation.Core;
using Xunit;

public sealed class SpeechPreferencesTests
{
    [Fact]
    public void ReconfiguringReadShortcutBalancesTheOriginalKeyRelease()
    {
        var input = new InputCommands { ReadAloudEnabled = true };
        input.Update(0xA2, true, false, true);
        input.Update(0xA4, true, false, true);
        Assert.Equal(new(InputCommand.None, true), input.Update('R', true, false, true));
        input.ReadAloudBinding = ShortcutSpec.Parse("Ctrl+Alt+J");
        Assert.Equal(new(InputCommand.None, true), input.Update('R', false, false, true));
        Assert.Equal(new(InputCommand.None, false), input.Update('R', true, false, true));
        Assert.Equal(new(InputCommand.None, false), input.Update('R', false, false, true));
        Assert.Equal(new(InputCommand.None, true), input.Update('J', true, false, true));
        Assert.Equal(new(InputCommand.ReadAloud, true), input.Update('J', false, false, true));
    }

    [Fact]
    public void ReadingWithControlAndShiftDoesNotAlsoToggleModifierOnlyDictation()
    {
        var input = new InputCommands {
            ReadAloudEnabled = true, ReadAloudBinding = ShortcutSpec.Parse("Ctrl+Shift+J")
        };
        input.Update(0xA2, true, false, true);
        input.Update(0xA0, true, false, true);
        Assert.Equal(new(InputCommand.None, true), input.Update('J', true, false, true));
        Assert.Equal(new(InputCommand.ReadAloud, true), input.Update('J', false, false, true));
        Assert.Equal(InputCommand.None, input.Update(0xA0, false, false, true).Command);
        Assert.Equal(InputCommand.None, input.Update(0xA2, false, false, true).Command);
    }

    [Fact]
    public async Task SpeechApiUsesSavedModelLanguageVoiceAndSpeed()
    {
        var settings = new Settings { Speech = new("supertonic-3", "sk", "F1", 0.9) };
        using var api = new ApiClient(settings, new SpeechHandler(), TimeSpan.FromSeconds(2), new string('k', 40));
        var response = await api.Synthesize("Ahoj.");
        Assert.Equal("cpu", response.Backend);
        Assert.Equal(new byte[] { 12, 34 }, response.Wave);
    }

    sealed class SpeechHandler : HttpMessageHandler
    {
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken token)
        {
            Assert.Equal("/v1/audio/speech", request.RequestUri!.AbsolutePath);
            using var body = JsonDocument.Parse(await request.Content!.ReadAsStringAsync(token));
            Assert.Equal("Ahoj.", body.RootElement.GetProperty("input").GetString());
            Assert.Equal("supertonic-3", body.RootElement.GetProperty("model").GetString());
            Assert.Equal("sk", body.RootElement.GetProperty("language").GetString());
            Assert.Equal("F1", body.RootElement.GetProperty("voice").GetString());
            Assert.Equal(0.9, body.RootElement.GetProperty("speed").GetDouble());
            var response = new HttpResponseMessage(HttpStatusCode.OK) { Content = new ByteArrayContent([12, 34]) };
            response.Content.Headers.ContentType = new("audio/wav");
            response.Headers.Add("X-Speech-Backend", "cpu");
            return response;
        }
    }
}
