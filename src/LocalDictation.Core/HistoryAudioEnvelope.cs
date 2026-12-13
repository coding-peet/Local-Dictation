using System.Buffers.Binary;

namespace LocalDictation.Core;

/// <summary>
/// Display energy from validated PCM16 on a fixed dBFS scale. Each time bucket
/// uses RMS energy: -54 dBFS and below is the display floor, -12 dBFS and above
/// fills the available height, and -24 dBFS occupies about 71%. These are display
/// references, not speech detection; wind and speech at the same energy look alike.
/// No recording-wide gain or peak normalization changes another bucket's scale.
/// </summary>
public static class HistoryAudioEnvelope
{
    public static float Measure(ReadOnlySpan<byte> pcm)
    {
        int count = pcm.Length / 2;
        double energy = 0;
        for (int i = 0; i < count; i++)
        {
            double sample = BinaryPrimitives.ReadInt16LittleEndian(pcm.Slice(i * 2, 2)) / 32768d;
            energy += sample * sample;
        }
        return energy == 0 ? 0 : (float)Math.Clamp((10 * Math.Log10(energy / count) + 54) / 42, 0, 1);
    }

    internal static float[] Create(ReadOnlySpan<byte> pcm)
    {
        var samples=pcm.Length/2;
        var envelope=new float[Math.Min(256,samples)];
        for(var bucket=0;bucket<envelope.Length;bucket++)
        {
            var start=(int)((long)bucket*samples/envelope.Length);
            var end=(int)((long)(bucket+1)*samples/envelope.Length);
            envelope[bucket]=Measure(pcm.Slice(start*2,(end-start)*2));
        }
        return envelope;
    }
}
