using System.Security.Cryptography;

namespace LocalDictation.Core;

public enum ReadAloudState { Idle, Preparing, Playing, Paused, Finished }

public interface IPlaybackSpeedOutput
{
    double PlaybackSpeed { set; }
}

public interface IStreamingSpeechOutput : IDisposable
{
    bool IsPlaying { get; }
    TimeSpan Position { get; }
    void Pause();
    void Resume();
    void Enqueue(byte[] pcm);
    void Complete();
}

/// <summary>Owns one read-aloud request, its playback, and its in-memory export on the caller's UI thread.</summary>
public sealed class ReadAloudPlayback(Func<string, CancellationToken, Task<SynthesisAudio>> synthesize,
    Func<byte[], IHistoryAudioOutput> outputFactory,
    Func<IStreamingSpeechOutput>? streamingFactory = null) : IDisposable
{
    public const int MaxTextLength = 500;
    public const int SampleRate = 24000;
    public const int MaxPcmBytes = SampleRate * 2 * 180;
    readonly HistoryAudioPlayback playback = new(outputFactory);
    CancellationTokenSource? currentRequest;
    IStreamingSpeechOutput? streamingOutput;
    byte[]? savedWave;
    public string? SourceText { get; private set; }
    public IReadOnlyList<float> Waveform { get; private set; } = [];
    bool disposed;

    public event Action? Changed;
    public ReadAloudState State { get; private set; }
    public bool CanSave => savedWave is not null;
    public bool IsPlaying => State == ReadAloudState.Playing;
    public bool IsActive => currentRequest is not null || State is ReadAloudState.Playing or ReadAloudState.Paused;
    public TimeSpan Position { get; private set; }
    public TimeSpan AvailableDuration { get; private set; }
    public double PlaybackSpeed { get; private set; } = 1;

    public void SetPlaybackSpeed(double speed)
    {
        if (!double.IsFinite(speed) || speed is < 0.75 or > 2)
            throw new ArgumentOutOfRangeException(nameof(speed));
        if (streamingOutput is IPlaybackSpeedOutput output) output.PlaybackSpeed = speed;
        playback.SetPlaybackSpeed(speed);
        PlaybackSpeed = speed;
    }

    public async Task ToggleAsync(Func<CancellationToken, Task<string?>> readText,
        Func<string, CancellationToken, Task<SynthesisAudio>>? selectedVoice = null,
        Func<string, CancellationToken, IAsyncEnumerable<byte[]>>? stream = null)
    {
        ObjectDisposedException.ThrowIf(disposed, this);
        Refresh();
        if (IsActive) { Stop(); return; }

        CloseOutput();
        ClearExport();
        SetPlaybackSpeed(1);
        Position = AvailableDuration = TimeSpan.Zero;
        using var request = new CancellationTokenSource();
        currentRequest = request;
        SetState(ReadAloudState.Preparing);
        try
        {
            var text = (await readText(request.Token))?.Trim();
            if (request.IsCancellationRequested) return;
            if (string.IsNullOrEmpty(text)) throw new InvalidOperationException("There is no text to read aloud.");
            if (text.Length > MaxTextLength) throw new InvalidOperationException($"Choose up to {MaxTextLength} characters to read aloud.");
            SourceText = text;
            if (stream is null)
            {
                var audio = await (selectedVoice ?? synthesize)(text, request.Token);
                if (request.IsCancellationRequested)
                {
                    CryptographicOperations.ZeroMemory(audio.Wave);
                    return;
                }
                playback.Load(audio.Wave, sampleRate: SampleRate);
                AvailableDuration = playback.Duration;
                playback.Play();
                savedWave = (byte[])audio.Wave.Clone();
                Waveform = playback.Peaks.ToArray();
                SetState(ReadAloudState.Playing);
            }
            else
            {
                await PlayStream(stream(text, request.Token), request.Token);
            }
        }
        catch (Exception) when (request.IsCancellationRequested) { }
        catch
        {
            if (ReferenceEquals(currentRequest, request)) Dismiss();
            throw;
        }
        finally
        {
            if (ReferenceEquals(currentRequest, request)) currentRequest = null;
        }
    }

    async Task PlayStream(IAsyncEnumerable<byte[]> parts, CancellationToken token)
    {
        using var pcm = new MemoryStream();
        const int bucketBytes = SampleRate * 2 / 20; // 50 ms of mono PCM16
        var completedBuckets = new List<float>();
        try
        {
            await foreach (var part in parts.WithCancellation(token))
            {
                try
                {
                    token.ThrowIfCancellationRequested();
                    if (part.Length == 0 || (part.Length & 1) != 0 || pcm.Length + part.Length > MaxPcmBytes)
                        throw new InvalidDataException("The speech stream returned invalid or excessive audio.");
                    pcm.Write(part);
                    AvailableDuration = TimeSpan.FromSeconds(pcm.Length / (double)(SampleRate * 2));
                    if (streamingOutput is null)
                    {
                        streamingOutput = (streamingFactory ?? throw new InvalidOperationException("No speech output is configured."))();
                        if (streamingOutput is IPlaybackSpeedOutput adjustable) adjustable.PlaybackSpeed = PlaybackSpeed;
                    }
                    streamingOutput.Enqueue(part);
                    int measuredBytes = completedBuckets.Count * bucketBytes;
                    var pending = pcm.GetBuffer().AsSpan(measuredBytes, (int)pcm.Length - measuredBytes);
                    while (pending.Length >= bucketBytes)
                    {
                        completedBuckets.Add(HistoryAudioEnvelope.Measure(pending[..bucketBytes]));
                        pending = pending[bucketBytes..];
                    }
                    Waveform = pending.IsEmpty ? [.. completedBuckets] :
                        [.. completedBuckets, HistoryAudioEnvelope.Measure(pending)];
                    if (State == ReadAloudState.Preparing) SetState(ReadAloudState.Playing);
                }
                finally { CryptographicOperations.ZeroMemory(part); }
            }
            token.ThrowIfCancellationRequested();
            if (streamingOutput is null || pcm.Length == 0)
                throw new InvalidDataException("The speech stream returned no audio.");
            savedWave = HistoryStore.WaveFromPcm(pcm.GetBuffer().AsSpan(0, (int)pcm.Length), SampleRate);
            Waveform = HistoryAudioEnvelope.Create(pcm.GetBuffer().AsSpan(0, (int)pcm.Length));
            streamingOutput.Complete();
            Changed?.Invoke();
        }
        finally { CryptographicOperations.ZeroMemory(pcm.GetBuffer().AsSpan(0, (int)pcm.Length)); }
    }

    public void Refresh()
    {
        if (!IsPlaying) return;
        if (streamingOutput is not null)
        {
            Position = Clip(streamingOutput.Position);
            if (currentRequest is not null || streamingOutput.IsPlaying) return;
            CloseOutput();
        }
        else
        {
            playback.Refresh();
            Position = playback.Position;
            if (playback.State == HistoryPlaybackState.Playing) return;
        }
        Position = AvailableDuration;
        SetState(CanSave ? ReadAloudState.Finished : ReadAloudState.Idle);
    }

    public void TogglePlayback()
    {
        Refresh();
        if (State == ReadAloudState.Playing)
        {
            if (streamingOutput is { } stream)
            {
                stream.Pause();
                Position = Clip(stream.Position);
            }
            else
            {
                playback.Pause();
                Position = playback.Position;
            }
            SetState(ReadAloudState.Paused);
            return;
        }
        if (State is not (ReadAloudState.Paused or ReadAloudState.Finished)) return;
        if (streamingOutput is { } source) source.Resume();
        else
        {
            EnsureLocalPlayback();
            playback.Seek(Position);
            playback.Play();
            Position = playback.Position;
        }
        SetState(ReadAloudState.Playing);
    }

    public void Seek(TimeSpan position)
    {
        if (!CanSave) return;
        bool resume = IsPlaying;
        if (streamingOutput is not null) CloseOutput();
        EnsureLocalPlayback();
        playback.Seek(Clip(position));
        Position = playback.Position;
        if (resume && Position < AvailableDuration) playback.Play();
        else
        {
            playback.Pause();
            SetState(Position >= AvailableDuration ? ReadAloudState.Finished : ReadAloudState.Paused);
        }
    }

    TimeSpan Clip(TimeSpan value) => value < TimeSpan.Zero ? TimeSpan.Zero : value > AvailableDuration ? AvailableDuration : value;

    void EnsureLocalPlayback()
    {
        if (!playback.HasAudio) playback.Load(CopyAudioToSave(), sampleRate: SampleRate);
    }

    public byte[] CopyAudioToSave() => savedWave is null
        ? throw new InvalidOperationException("Wait until all audio has been generated.")
        : (byte[])savedWave.Clone();

    public void Stop()
    {
        var request = currentRequest;
        currentRequest = null;
        request?.Cancel();
        try { CloseOutput(); }
        finally
        {
            Position = TimeSpan.Zero;
            if (!CanSave)
            {
                AvailableDuration = TimeSpan.Zero;
                ClearExport();
            }
            SetState(CanSave ? ReadAloudState.Finished : ReadAloudState.Idle);
        }
    }

    public void Dismiss()
    {
        ClearExport();
        Stop();
    }

    void ClearExport()
    {
        if (savedWave is not null) CryptographicOperations.ZeroMemory(savedWave);
        savedWave = null;
        SourceText = null;
        Waveform = [];
    }

    void CloseOutput()
    {
        var output = streamingOutput;
        streamingOutput = null;
        try { output?.Dispose(); }
        finally
        {
            try { playback.Stop(); }
            finally { playback.Clear(); }
        }
    }

    void SetState(ReadAloudState value)
    {
        if (State == value) return;
        State = value;
        Changed?.Invoke();
    }

    public void Dispose()
    {
        if (disposed) return;
        disposed = true;
        Dismiss();
    }
}
