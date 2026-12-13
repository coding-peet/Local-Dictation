using System.Windows;
using LocalDictation.Core;

namespace LocalDictation.App.Views;

internal static class SpeechWaveExport
{
    public static bool Save(byte[] wave, Window? owner = null)
    {
        var dialog = new Microsoft.Win32.SaveFileDialog
        {
            Title = "Save read-aloud audio",
            Filter = "WAV audio (*.wav)|*.wav",
            DefaultExt = ".wav",
            FileName = "Local Dictation - read aloud",
            AddExtension = true,
        };
        if ((owner is null ? dialog.ShowDialog() : dialog.ShowDialog(owner)) != true) return false;
        AtomicFile.Write(dialog.FileName, wave);
        return true;
    }
}
