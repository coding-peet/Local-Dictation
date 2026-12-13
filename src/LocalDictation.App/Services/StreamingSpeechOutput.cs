using System.Threading;
using LocalDictation.Core;
using NAudio.Wave;

namespace LocalDictation.App.Services;

/// <summary>Feeds one output device from a progressively filled PCM queue.</summary>
internal sealed class StreamingSpeechOutput : IStreamingSpeechOutput, IPlaybackSpeedOutput
{
    readonly SpeechBuffer buffer = new();
    readonly WaveOut device;
    readonly SpeechTempoWaveProvider tempo;
    bool started;
    int stopped;
    Exception? failure;

    public StreamingSpeechOutput()
    {
        tempo = new(buffer, () => buffer.EndOfInput);
        var context = SynchronizationContext.Current;
        try
        {
            SynchronizationContext.SetSynchronizationContext(null);
            device = new WaveOut { BufferMilliseconds = 70, NumberOfBuffers = 2 };
        }
        finally { SynchronizationContext.SetSynchronizationContext(context); }
        try
        {
            device.Init(tempo);
            device.PlaybackStopped += (_, args) =>
            {
                Volatile.Write(ref failure, args.Exception);
                Volatile.Write(ref stopped, 1);
            };
        }
        catch { device.Dispose(); throw; }
    }

    public bool IsPlaying
    {
        get
        {
            if (Volatile.Read(ref failure) is { } error)
                throw new InvalidOperationException("The speech audio output stopped unexpectedly.", error);
            return Volatile.Read(ref stopped) == 0 && !tempo.Drained && device.PlaybackState == PlaybackState.Playing;
        }
    }

    public TimeSpan Position => started
        ? tempo.SourcePosition(device.GetPosition())
        : TimeSpan.Zero;

    public double PlaybackSpeed { set => tempo.Speed = value; }

    public void Pause() => device.Pause();
    public void Resume() => device.Play();

    public void Enqueue(byte[] pcm)
    {
        buffer.Enqueue(pcm);
        if (started) return;
        device.Play();
        started = true;
    }

    public void Complete() => buffer.Complete();

    public void Dispose()
    {
        try { device.Dispose(); }
        finally { tempo.Clear(); buffer.Clear(); }
    }

    sealed class SpeechBuffer : IWaveProvider
    {
        readonly BufferedWaveProvider queue = new(new WaveFormat(ReadAloudPlayback.SampleRate, 16, 1),
            TimeSpan.FromSeconds(180)) { ReadFully = false };
        readonly object gate = new();
        bool completed;
        public bool EndOfInput
        {
            get { lock (gate) return completed && queue.BufferedBytes == 0; }
        }

        public WaveFormat WaveFormat => queue.WaveFormat;

        public void Enqueue(byte[] pcm)
        {
            lock (gate) queue.AddSamples(pcm, 0, pcm.Length);
        }

        public void Complete()
        {
            lock (gate) completed = true;
        }

        public void Clear()
        {
            lock (gate)
            {
                completed = true;
                queue.ClearBuffer();
            }
        }

        public int Read(byte[] destination, int offset, int count)
        {
            lock (gate) return queue.Read(destination.AsSpan(offset, count));
        }
        public int Read(Span<byte> destination)
        {
            lock (gate) return queue.Read(destination);
        }
    }
}
