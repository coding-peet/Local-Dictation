using System.Buffers.Binary;
using System.Runtime.CompilerServices;
using LocalDictation.Core;
using Xunit;

public sealed class ProgressiveSpeechTests
{
    [Fact]
    public async Task BeginsOutputBeforeSecondSegmentAndSavesTheCompleteAudio()
    {
        var remainder = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var output = new Output();
        using var reader = new ReadAloudPlayback(UnexpectedWave, _ => throw new InvalidOperationException(), () => output);
        var request = reader.ToggleAsync(_ => Task.FromResult<string?>("Ahoj."), stream: Stream);
        Assert.Equal(ReadAloudState.Playing, reader.State);
        Assert.False(reader.CanSave);
        Assert.Equal(new byte[] { 1, 2 }, output.Audio);
        Assert.False(request.IsCompleted);
        Assert.Single(reader.Waveform);
        reader.SetPlaybackSpeed(1.5);
        Assert.Equal(1.5, output.PlaybackSpeed);
        Assert.Equal(ReadAloudState.Playing, reader.State);
        Assert.False(output.Disposed);
        Assert.False(request.IsCompleted);

        reader.TogglePlayback();
        Assert.Equal(ReadAloudState.Paused, reader.State);
        Assert.Single(reader.Waveform);
        remainder.SetResult(true);
        await request;
        Assert.Equal(ReadAloudState.Paused, reader.State);
        reader.TogglePlayback();
        Assert.Equal(ReadAloudState.Playing, reader.State);
        Assert.True(reader.CanSave);
        var wav = reader.CopyAudioToSave();
        Assert.Equal(24000, BinaryPrimitives.ReadInt32LittleEndian(wav.AsSpan(24, 4)));
        Assert.Equal(new byte[] { 1, 2, 3, 4 }, wav[44..]);
        Assert.True(output.Completed);
        output.IsPlaying = false;
        reader.Refresh();
        Assert.Equal(ReadAloudState.Finished, reader.State);
        reader.Dismiss();
        Assert.False(reader.CanSave);

        async IAsyncEnumerable<byte[]> Stream(string _, [EnumeratorCancellation] CancellationToken token)
        {
            yield return [1, 2];
            await remainder.Task.WaitAsync(token);
            yield return [3, 4];
        }
    }

    [Fact]
    public async Task CancellingAfterFirstSegmentDisposesOutputAndDoesNotOfferAPartialSave()
    {
        var output = new Output();
        using var reader = new ReadAloudPlayback(UnexpectedWave, _ => throw new InvalidOperationException(), () => output);
        var request = reader.ToggleAsync(_ => Task.FromResult<string?>("Ahoj."), stream: Stream);
        Assert.True(reader.IsPlaying);
        reader.Stop();
        await request;
        Assert.True(output.Disposed);
        Assert.False(reader.CanSave);
        Assert.Equal(ReadAloudState.Idle, reader.State);
        Assert.Null(reader.SourceText);
        Assert.Empty(reader.Waveform);

        static async IAsyncEnumerable<byte[]> Stream(string _, [EnumeratorCancellation] CancellationToken token)
        {
            yield return [1, 2];
            await Task.Delay(Timeout.Infinite, token);
        }
    }

    [Fact]
    public async Task CompletedAudioCanBeSoughtAndReplayedWithoutAnotherSynthesis()
    {
        var stream = new Output();
        var replay = new Replay();
        var opens = 0;
        using var reader = new ReadAloudPlayback(UnexpectedWave, _ => { opens++; return replay; }, () => stream);
        await reader.ToggleAsync(_ => Task.FromResult<string?>("Ahoj."), stream: Stream);
        Assert.Equal(TimeSpan.FromSeconds(2), reader.AvailableDuration);
        stream.IsPlaying = false;
        reader.Refresh();
        Assert.Equal(ReadAloudState.Finished, reader.State);
        reader.Seek(TimeSpan.FromSeconds(1));
        Assert.Equal(ReadAloudState.Paused, reader.State);
        Assert.Equal(TimeSpan.FromSeconds(1), reader.Position);
        Assert.Equal(0, opens);

        reader.SetPlaybackSpeed(1.25);
        reader.TogglePlayback();
        Assert.Equal(1, opens);
        Assert.Equal(1.25, replay.PlaybackSpeed);
        reader.SetPlaybackSpeed(0.75);
        Assert.Equal(0.75, replay.PlaybackSpeed);
        Assert.Equal(1, opens);
        Assert.True(replay.IsPlaying);
        Assert.All(reader.Waveform.Take(reader.Waveform.Count / 2), value => Assert.Equal(0, value));
        Assert.All(reader.Waveform.Skip(reader.Waveform.Count / 2), value => Assert.InRange(value, .70f, .73f));
        Assert.Equal(TimeSpan.FromSeconds(1), replay.Position);

        static async IAsyncEnumerable<byte[]> Stream(string _, [EnumeratorCancellation] CancellationToken token)
        {
            await Task.Yield();
            token.ThrowIfCancellationRequested();
            var pcm = new byte[96000];
            for (int i = 48000; i < pcm.Length; i += 2)
                BinaryPrimitives.WriteInt16LittleEndian(pcm.AsSpan(i,2), 2048);
            yield return pcm;
        }
    }

    sealed class Replay : IHistoryAudioOutput, IPlaybackSpeedOutput
    {
        public double PlaybackSpeed { get; set; } = 1;
        public TimeSpan Position { get; set; }
        public bool IsPlaying { get; private set; }
        public void Play() => IsPlaying = true;
        public void Pause() => IsPlaying = false;
        public void Stop() => IsPlaying = false;
        public void Dispose() { }
    }

    static Task<SynthesisAudio> UnexpectedWave(string _, CancellationToken token) => throw new InvalidOperationException();

    sealed class Output : IStreamingSpeechOutput, IPlaybackSpeedOutput
    {
        public double PlaybackSpeed { get; set; } = 1;
        public bool IsPlaying { get; set; }
        public TimeSpan Position { get; set; }
        public void Pause() => IsPlaying = false;
        public void Resume() => IsPlaying = true;
        public bool Completed { get; private set; }
        public bool Disposed { get; private set; }
        public List<byte> Audio { get; } = [];
        public void Enqueue(byte[] pcm) { Audio.AddRange(pcm); IsPlaying = true; }
        public void Complete() => Completed = true;
        public void Dispose() { IsPlaying = false; Disposed = true; }
    }
}
