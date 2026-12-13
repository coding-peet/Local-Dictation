using System.Buffers.Binary;
using LocalDictation.Core;
using Xunit;

public sealed class ReadAloudTests
{
    [Fact]
    public void ReadAloudChordSuppressesRepeatAndLeavesTheRecordingShortcutIndependent()
    {
        var input = new InputCommands { ReadAloudEnabled = true };
        input.Update(0xA2, true, false, true);
        input.Update(0xA4, true, false, true);
        for (var press = 0; press < 2; press++)
        {
            Assert.Equal(new(InputCommand.None, true), input.Update('R', true, false, true));
            Assert.Equal(new(InputCommand.None, true), input.Update('R', true, false, true));
            Assert.Equal(new(InputCommand.ReadAloud, true), input.Update('R', false, false, true));
        }
        input.Update(0xA4, false, false, true);
        input.Update(0xA0, true, false, true);
        Assert.Equal(InputCommand.Toggle, input.Update(0xA0, false, false, true).Command);
    }

    [Fact]
    public void AltGrTypingDoesNotStartReading()
    {
        var input = new InputCommands { ReadAloudEnabled = true };
        input.Update(0xA2, true, false, true);
        input.Update(0xA5, true, false, true);
        Assert.Equal(new(InputCommand.None, false), input.Update('R', true, false, true));
        Assert.Equal(new(InputCommand.None, false), input.Update('R', false, false, true));
    }

    [Fact]
    public async Task SecondInvocationStopsActualPlaybackOwnershipWithoutReadingAnotherSelection()
    {
        var wave = Sample();
        var output = new Output();
        using var reader = new ReadAloudPlayback((text, _) =>
        {
            Assert.Equal("Ahoj", text);
            return Task.FromResult(new SynthesisAudio(wave, "cpu"));
        }, _ => output);
        await reader.ToggleAsync(_ => Task.FromResult<string?>(" Ahoj "));
        Assert.True(output.IsPlaying);
        await reader.ToggleAsync(_ => throw new InvalidOperationException("Stop must not read the source."));
        Assert.False(reader.IsActive);
        Assert.False(output.IsPlaying);
        Assert.True(output.Disposed);
        Assert.All(wave, value => Assert.Equal(0, value));
    }

    [Fact]
    public async Task SecondInvocationDuringSynthesisDiscardsEvenALateSuccessfulResponse()
    {
        var reply = new TaskCompletionSource<SynthesisAudio>(TaskCreationOptions.RunContinuationsAsynchronously);
        var wave = Sample();
        var token = CancellationToken.None;
        var opened = false;
        using var reader = new ReadAloudPlayback((_, cancellation) => { token = cancellation; return reply.Task; },
            _ => { opened = true; return new Output(); });
        var first = reader.ToggleAsync(_ => Task.FromResult<string?>("Ahoj"));
        Assert.True(reader.IsActive);
        await reader.ToggleAsync(_ => throw new InvalidOperationException("Stop must not read the source."));
        Assert.True(token.IsCancellationRequested);
        reply.SetResult(new(wave, "cpu"));
        await first;
        Assert.False(reader.IsActive);
        Assert.False(opened);
        Assert.All(wave, value => Assert.Equal(0, value));
    }

    [Fact]
    public async Task CompletedReadIsArchivedOnlyOnExplicitSaveAndReopensAsTheSameWav()
    {
        if (!OperatingSystem.IsWindows()) return;
        var directory = Path.Combine(Path.GetTempPath(), Guid.NewGuid().ToString("N"));
        try
        {
            var wave = Sample(48000);
            var expected = wave.ToArray();
            using var reader = new ReadAloudPlayback((_, _) => Task.FromResult(new SynthesisAudio(wave, "cpu")), _ => new Output());
            var store = new ReadAloudHistoryStore(directory);

            await reader.ToggleAsync(_ => Task.FromResult<string?>("Tento text ostane len v pamäti."));
            Assert.Empty(store.Load());
            Assert.False(Directory.Exists(directory));

            var id = Guid.NewGuid();
            var preferences = new SpeechPreferences("supertonic-3", "sk", "F1", 1);
            var saved = reader.CopyAudioToSave();
            store.Save(id, preferences, saved, reader.SourceText);
            store.Save(id, preferences, saved, "Duplicate must not replace the original text.");
            reader.Dismiss();
            Assert.Null(reader.SourceText);

            var reopened = new ReadAloudHistoryStore(directory);
            var entry = Assert.Single(reopened.Load());
            Assert.Equal(id, entry.Id);
            Assert.Equal(preferences, entry.Preferences);
            Assert.Equal("Tento text ostane len v pamäti.", entry.Text);
            Assert.Equal(1, entry.DurationSeconds);
            var output = new Output();
            using var replay = new HistoryAudioPlayback(wav =>
            {
                Assert.Equal(expected, wav);
                return output;
            });
            replay.Load(reopened.ReadAudio(id), ReadAloudPlayback.SampleRate);
            Assert.Equal(TimeSpan.FromSeconds(1), replay.Duration);
            Assert.False(output.IsPlaying);
            replay.Play();
            Assert.True(output.IsPlaying);
            Assert.Equal(2, Directory.GetFiles(directory).Length);
            var legacyId = Guid.NewGuid();
            store.Save(legacyId, preferences, expected);
            Assert.Null(reopened.Load().Single(item => item.Id == legacyId).Text);
            Assert.Equal(expected, reopened.ReadAudio(legacyId));
            reopened.Delete(id);
            reopened.Delete(id);
            Assert.Equal(legacyId, Assert.Single(reopened.Load()).Id);
            Assert.Equal(2, Directory.GetFiles(directory).Length);
            Assert.Throws<FileNotFoundException>(() => reopened.ReadAudio(id));
            Assert.All(Directory.GetFiles(directory), file =>
                Assert.False(File.ReadAllBytes(file).AsSpan().StartsWith("RIFF"u8)));
        }
        finally
        {
            if (Directory.Exists(directory)) Directory.Delete(directory, true);
        }
    }

    static byte[] Sample(int pcmBytes = 2)
    {
        var wav = new byte[44 + pcmBytes];
        "RIFF"u8.CopyTo(wav);
        BinaryPrimitives.WriteInt32LittleEndian(wav.AsSpan(4), 36 + pcmBytes);
        "WAVEfmt "u8.CopyTo(wav.AsSpan(8));
        BinaryPrimitives.WriteInt32LittleEndian(wav.AsSpan(16), 16);
        BinaryPrimitives.WriteInt16LittleEndian(wav.AsSpan(20), 1);
        BinaryPrimitives.WriteInt16LittleEndian(wav.AsSpan(22), 1);
        BinaryPrimitives.WriteInt32LittleEndian(wav.AsSpan(24), 24000);
        BinaryPrimitives.WriteInt32LittleEndian(wav.AsSpan(28), 48000);
        BinaryPrimitives.WriteInt16LittleEndian(wav.AsSpan(32), 2);
        BinaryPrimitives.WriteInt16LittleEndian(wav.AsSpan(34), 16);
        "data"u8.CopyTo(wav.AsSpan(36));
        BinaryPrimitives.WriteInt32LittleEndian(wav.AsSpan(40), pcmBytes);
        return wav;
    }

    sealed class Output : IHistoryAudioOutput
    {
        public TimeSpan Position { get; set; }
        public bool IsPlaying { get; private set; }
        public bool Disposed { get; private set; }
        public void Play() => IsPlaying = true;
        public void Pause() => IsPlaying = false;
        public void Stop() => IsPlaying = false;
        public void Dispose() { Disposed = true; IsPlaying = false; }
    }
}
