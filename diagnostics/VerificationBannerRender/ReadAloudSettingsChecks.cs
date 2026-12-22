using System.IO;
using System.Reflection;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using LocalDictation.App;
using LocalDictation.App.Views;
using LocalDictation.Core;

static class ReadAloudSettingsChecks
{
    const BindingFlags Members = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance;
    static FieldInfo Field(string name) => typeof(SettingsWindow).GetField(name, Members)!;
    static T Get<T>(SettingsWindow window, string name) => (T)Field(name).GetValue(window)!;
    static void Invoke(SettingsWindow window, string name, params object[] args) =>
        typeof(SettingsWindow).GetMethod(name, Members)!.Invoke(window, args);
    static void Require(bool value, string error)
    {
        if (!value) throw new InvalidOperationException(error);
    }

    public static void Run(string output, List<string> checks)
    {
        var owner = ReviewWorkflowChecks.Controller(output, new ReviewDocument());
        var constructor = typeof(SettingsWindow).GetConstructor(Members, null, [typeof(AppController), typeof(bool)], null)!;
        var window = (SettingsWindow)constructor.Invoke([owner, false]);
        try
        {
            var navigation = Get<ListBox>(window, "navigation");
            var sample = Get<Button>(window, "playSpeechSample");
            var section = navigation.Items[(int)MainSection.Dictation + 1] as ListBoxItem;
            Require(section is not null && AutomationProperties.GetName(section) == "Read aloud", "Read aloud is missing below Dictation.");
            Field("loadingSpeechCatalog").SetValue(window, true);
            Field("speechCatalogMessage").SetValue(window, "");
            Field("speechCatalogEndpoint").SetValue(window, owner.Settings.Endpoint);
            Field("speechCatalog").SetValue(window, new SpeechModelInfo[] {
                new() { Id = "piper-lili", Name = "Piper Lili", Languages = ["sk"], Voices = [new("lili", "Lili")], Installed = true },
                new() { Id = "supertonic-3", Name = "Supertonic 3", Languages = ["en", "sk"],
                        Voices = [new("F1", "F1"), new("M1", "M1")], Installed = true, CanRemove = true }
            });
            navigation.SelectedIndex = (int)MainSection.ReadAloud;
            Invoke(window, "RefreshSpeechControls");
            Require(sample.IsEnabled && Get<ComboBox>(window, "speechVoice").SelectedValue as string == "lili", "Default voice cannot be previewed.");
            var noteSpeech = Get<ComboBox>(window, "palaSpeechModel");
            Require(noteSpeech.Items.Count == 3 && noteSpeech.SelectedIndex == 0,
                "The Note picker must list each installed Slovak voice and match Read aloud.");
            noteSpeech.SelectedIndex = 2;
            Require(Settings.Load().Speech == new SpeechPreferences("supertonic-3", "sk", "M1", 1) &&
                    Get<ComboBox>(window, "speechVoice").SelectedValue as string == "M1",
                "Switching the Note voice must persist the same Read aloud model and voice.");
            noteSpeech.SelectedIndex = 0;
            Require(Settings.Load().Speech == SpeechPreferences.Default, "Switching back to Piper failed.");
            Get<ComboBox>(window, "speechModel").SelectedValue = "supertonic-3";
            var voicePicker = Get<ComboBox>(window, "speechVoice");
            Require(voicePicker.Items.Cast<SpeechVoiceInfo>().SequenceEqual(
                    new SpeechVoiceInfo[] { new("F1", "Sarah (F1)"), new("M1", "Alex (M1)") }) &&
                    voicePicker.DisplayMemberPath == nameof(SpeechVoiceInfo.Name) &&
                    voicePicker.SelectedValuePath == nameof(SpeechVoiceInfo.Id),
                "The Supertonic voice picker must display names with codes and keep the original voice IDs.");
            Get<ComboBox>(window, "speechLanguage").SelectedValue = "en";
            Get<ComboBox>(window, "speechVoice").SelectedValue = "M1";
            Get<ComboBox>(window, "speechTempo").SelectedValue = 0.9;
            Require(noteSpeech.SelectedIndex == 2, "Read aloud must update the visible Kubo Note voice.");
            Require(owner.Settings.Speech == new SpeechPreferences("supertonic-3", "en", "M1", 0.9) &&
                    Settings.Load().Speech == owner.Settings.Speech, "The speech controls did not save the selected combination.");

            noteSpeech.SelectedIndex = 1;
            Require(Settings.Load().Speech == new SpeechPreferences("supertonic-3", "en", "F1", 0.9),
                "Changing the Note voice must preserve the desktop language and speed.");
            Get<ComboBox>(window, "speechLanguage").SelectedValue = "auto";
            var dictationPreferences = owner.Settings.PreferredLanguages.ToArray();
            Invoke(window, "ChangePreferredSpeechLanguage", "en", false);
            Invoke(window, "ChangePreferredSpeechLanguage", "en", true);
            Require(Settings.Load().Speech.Language == "auto" &&
                    Settings.Load().SpeechPreferredLanguages.SequenceEqual(new[]{"sk","en"}) &&
                    owner.Settings.PreferredLanguages.SequenceEqual(dictationPreferences),
                "Read aloud Auto and its preferred tags must persist separately from Dictation.");
            Require(Get<WrapPanel>(window, "preferredSpeechLanguages").Children.OfType<PreferredLanguagesPanel>().Any(),
                "Read aloud must reuse the Dictation language tags.");

            Get<ComboBox>(window, "speechLanguage").SelectedValue = "sk";
            Get<ComboBox>(window, "speechVoice").SelectedValue = "F1";
            Get<ComboBox>(window, "speechTempo").SelectedValue = 1.0;
            Require(owner.Settings.Speech == new SpeechPreferences("supertonic-3", "sk", "F1", 1.0),
                "Restoring the Slovak preview settings did not update the saved voice.");

            Get<ComboBox>(window, "speechLanguage").SelectedValue = "auto";
            foreach (var (width, height) in new[] { (640, 620), (1040, 820) })
            {
                var root = (FrameworkElement)window.Content;
                root.Measure(new Size(width, height));
                root.Arrange(new Rect(0, 0, width, height));
                root.UpdateLayout();
                Require(sample.ActualWidth >= 48 && sample.ActualHeight >= 40, "Sample action disappeared at a supported size.");
                var voice = Get<ComboBox>(window, "speechVoice");
                var speed = Get<ComboBox>(window, "speechTempo");
                var speedRow = (Grid)speed.Parent;
                var info = speedRow.Children.OfType<Button>().Single();
                var voiceStart = voice.TranslatePoint(new Point(), root);
                var speedStart = speed.TranslatePoint(new Point(), root);
                var infoStart = info.TranslatePoint(new Point(), root);
                Require(Math.Abs(voiceStart.Y - speedStart.Y) < 1 &&
                        voiceStart.X + voice.ActualWidth + 10 <= speedStart.X &&
                        Math.Abs(voice.ActualHeight - speed.ActualHeight) < 1 &&
                        speed.ActualWidth is >= 72 and <= 88 && infoStart.X + info.ActualWidth <= width &&
                        AutomationProperties.GetName(info) == "About Speed" &&
                        AutomationProperties.GetHelpText(info).Contains("current playback"),
                    "Voice and Speed must align side by side with room for the speed explanation.");
                var bitmap = new RenderTargetBitmap(width, height, 96, 96, PixelFormats.Pbgra32);
                bitmap.Render(root);
                var png = new PngBitmapEncoder();
                png.Frames.Add(BitmapFrame.Create(bitmap));
                using var file = File.Create(Path.Combine(output, $"read-aloud-{width}.png"));
                png.Save(file);
            }

            navigation.SelectedIndex = (int)MainSection.Models;
            Invoke(window, "RefreshInstalledModels");
            var models = Get<DataGrid>(window, "installedModels");
            var rows = models.Items.Cast<object>().ToArray();
            string Capability(object row) => (string)row.GetType().GetProperty("Capabilities")!.GetValue(row)!;
            Require(rows.Any(row => Capability(row) == "Transcription") &&
                    rows.Count(row => Capability(row) == "Synthesis") == 2,
                "The installed table does not include both recognition and speech models.");
            string ModelId(object row) => (string)row.GetType().GetProperty("Id")!.GetValue(row)!;
            string ModelTest(string id)
            {
                var row = models.Items.Cast<object>().Single(row => ModelId(row) == id);
                return (string)row.GetType().GetProperty("Test")!.GetValue(row)!;
            }
            Require(ModelTest("supertonic-3") == "Not tested", "A synthesis model must start untested.");
            typeof(AppController).GetField("testedSpeechModels", Members)!.SetValue(owner,
                new HashSet<(string, string)> { (owner.Settings.Endpoint, "supertonic-3"), ("http://localhost:99", "piper-lili") });
            Invoke(window, "RefreshInstalledModels");
            Require(ModelTest("supertonic-3") == "Tested" && ModelTest("piper-lili") == "Not tested",
                "A successful synthesis test must update only its model and local service address.");
            typeof(AppController).GetMethod("ForgetSpeechModelTest", Members)!.Invoke(owner, [owner.Settings.Endpoint, "supertonic-3"]);
            Invoke(window, "RefreshInstalledModels");
            Require(ModelTest("supertonic-3") == "Not tested", "A changed model retained a stale synthesis test.");
            checks.Add("synthesis test row reflects the current model and local service");
            owner.Models.Add(new ModelInfo { Id = "piper-lili", Name = "Synthetic dual-capability fixture", Installed = true });
            Invoke(window, "RefreshInstalledModels");
            Require(models.Items.Cast<object>().Count(row => Capability(row) == "Both") == 1,
                "A model with two capabilities did not appear as a single combined row.");
            var modelRoot = (FrameworkElement)window.Content;
            var narrowSize = new Size(640, 620);
            modelRoot.Measure(narrowSize);
            modelRoot.Arrange(new Rect(narrowSize));
            modelRoot.UpdateLayout();
            Require(models.Columns.Count == 4 && models.Columns.Sum(column => column.ActualWidth) <= models.ActualWidth + 1,
                $"The installed-model table overflows at minimum width: table={models.ActualWidth}; columns={string.Join(",", models.Columns.Select(x => x.ActualWidth))}.");
            var modelBitmap = new RenderTargetBitmap(640, 620, 96, 96, PixelFormats.Pbgra32);
            modelBitmap.Render(modelRoot);
            var modelPng = new PngBitmapEncoder();
            modelPng.Frames.Add(BitmapFrame.Create(modelBitmap));
            using (var modelFile = File.Create(Path.Combine(output, "model-capabilities.png"))) modelPng.Save(modelFile);
            Get<ComboBox>(window, "speechManagedModel").SelectedValue = "supertonic-3";
            Require(Get<Button>(window, "testSpeechModel").IsEnabled &&
                    !Get<Button>(window, "removeSpeechModel").IsEnabled,
                "Testing an installed model or protecting the active voice failed.");
            navigation.SelectedIndex = (int)MainSection.General;
            Field("focusReadShortcutRecorder").SetValue(window, (Func<bool>)(() => true));
            Invoke(window, "BeginShortcutCapture", true);
            var input = typeof(AppController).GetField("input", Members)!.GetValue(owner)!;
            bool Capturing() => (bool)input.GetType().GetProperty("CapturingShortcut")!.GetValue(input)!;
            Require(Capturing(), "Read aloud shortcut editor did not start capturing.");
            Invoke(window, "ProcessShortcutKey", Key.LeftCtrl, true);
            Invoke(window, "ProcessShortcutKey", Key.LeftAlt, true);
            Invoke(window, "ProcessShortcutKey", Key.J, true);
            Invoke(window, "ProcessShortcutKey", Key.J, false);
            Invoke(window, "ProcessShortcutKey", Key.LeftAlt, false);
            Invoke(window, "ProcessShortcutKey", Key.LeftCtrl, false);
            Require(!Capturing() && owner.Settings.ReadAloudShortcut == "Ctrl+Alt+J" &&
                    Settings.Load().ReadAloudShortcut == "Ctrl+Alt+J" && owner.Settings.Shortcut == "Ctrl+Shift",
                "Changing the reading shortcut did not save independently of dictation.");
            checks.Add("Read aloud page, settings persistence, live model actions and independent shortcut editor");
        }
        finally { window.Close(); }
    }
}
