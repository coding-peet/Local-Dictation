using System.Diagnostics;
using System.Runtime.InteropServices;
using NAudio.Wave;
using SoundTouch;

namespace LocalDictation.App.Services;

/// <summary>Changes mono PCM tempo without resampling or changing the output device.</summary>
internal sealed class SpeechTempoWaveProvider : IWaveProvider
{
    readonly IWaveProvider source;
    readonly Func<bool>? endOfInput;
    readonly SoundTouchProcessor processor;
    readonly object gate = new();
    readonly byte[] inputBytes = new byte[960];
    readonly float[] input = new float[480];
    readonly float[] output = new float[480];
    // The device counts underrun silence. SoundTouch counts only real audio,
    // so keep both clocks and map the active tempo back to the source timeline.
    readonly List<(long DeviceStart, long AudioStart, bool Silence)> deviceSpans = [];
    readonly List<(double AudioStart, long SourceStart, double Speed)> tempos = [];
    long deviceFrames, audioFrames, sourceFrames, drainedAt;
    double expectedAudioFrames;
    double speed = 1;
    bool flushed;

    public SpeechTempoWaveProvider(IWaveProvider source, Func<bool>? endOfInput = null)
    {
        this.source = source;
        this.endOfInput = endOfInput;
        processor = new() { SampleRate = WaveFormat.SampleRate, Channels = 1 };
    }

    public WaveFormat WaveFormat => source.WaveFormat;
    public double Speed { set => Volatile.Write(ref speed, value); }
    public bool Drained => Volatile.Read(ref drainedAt) is var stamp && stamp != 0 &&
        Stopwatch.GetElapsedTime(stamp) > TimeSpan.FromMilliseconds(160);

    public TimeSpan SourcePosition(long deviceBytes)
    {
        lock (gate)
        {
            var played = Math.Clamp(deviceBytes / 2, 0, deviceFrames);
            var deviceSpan = deviceSpans.FindLast(span => span.DeviceStart <= played);
            var realAudio = deviceSpan.AudioStart + (deviceSpan.Silence ? 0 : played - deviceSpan.DeviceStart);
            if (flushed && played == deviceFrames) return TimeSpan.FromSeconds(sourceFrames / (double)WaveFormat.SampleRate);
            var tempo = tempos.FindLast(span => span.AudioStart <= realAudio);
            var position = Math.Min(sourceFrames, tempo.SourceStart + (realAudio - tempo.AudioStart) * tempo.Speed);
            return TimeSpan.FromSeconds(position / WaveFormat.SampleRate);
        }
    }

    public int Read(byte[] buffer, int offset, int count) => Read(buffer.AsSpan(offset, count));

    public int Read(Span<byte> buffer)
    {
        lock (gate)
        {
            var samples = MemoryMarshal.Cast<byte, short>(buffer);
            var filled = 0;
            while (filled < samples.Length)
            {
                var received = processor.ReceiveSamples(output, Math.Min(output.Length, samples.Length - filled));
                if (received > 0)
                {
                    for (var i = 0; i < received; i++)
                        samples[filled + i] = (short)Math.Clamp(MathF.Round(output[i] * 32768), short.MinValue, short.MaxValue);
                    filled += received;
                    AdvanceDevice(received, false);
                }
                else if (flushed) break;
                else if (!FeedProcessor())
                {
                    samples[filled..].Clear();
                    AdvanceDevice(samples.Length - filled, true);
                    return samples.Length * 2;
                }
            }
            if (filled == 0 && flushed)
                Interlocked.CompareExchange(ref drainedAt, Stopwatch.GetTimestamp(), 0);
            return filled * 2;
        }
    }

    bool FeedProcessor()
    {
        var size = source.Read(inputBytes.AsSpan()) / 2;
        if (size == 0)
        {
            if (endOfInput?.Invoke() == false) return false;
            processor.Flush();
            flushed = true;
            return true;
        }
        var currentSpeed = Volatile.Read(ref speed);
        if (tempos.Count == 0 || tempos[^1].Speed != currentSpeed)
        {
            tempos.Add((expectedAudioFrames, sourceFrames, currentSpeed));
            processor.Tempo = currentSpeed;
        }
        var pcm = MemoryMarshal.Cast<byte, short>(inputBytes.AsSpan(0, size * 2));
        for (var i = 0; i < size; i++) input[i] = pcm[i] / 32768f;
        processor.PutSamples(input.AsSpan(0, size), size);
        sourceFrames += size;
        expectedAudioFrames += size / currentSpeed;
        return true;
    }

    void AdvanceDevice(int samples, bool silence)
    {
        if (deviceSpans.Count == 0 || deviceSpans[^1].Silence != silence)
            deviceSpans.Add((deviceFrames, audioFrames, silence));
        if (!silence) audioFrames += samples;
        deviceFrames += samples;
    }

    public void Clear()
    {
        lock (gate)
        {
            processor.Clear();
            Array.Clear(inputBytes);
            Array.Clear(input);
            Array.Clear(output);
        }
    }
}
