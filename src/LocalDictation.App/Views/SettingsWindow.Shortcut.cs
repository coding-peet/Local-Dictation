using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Input;
using LocalDictation.Core;
using MaterialDesignThemes.Wpf;

namespace LocalDictation.App.Views;

public sealed partial class SettingsWindow
{
    readonly TextBlock shortcutCaptureHint=Ui.Text("",12);
    readonly WrapPanel shortcutKeys=new(){VerticalAlignment=VerticalAlignment.Center};
    readonly TextBlock shortcutAction=Ui.Text("",12,true);
    readonly RadioButton shortcutPress=new(){Content="Press to start/stop",GroupName="RecordingShortcutMode",MinHeight=48,Margin=new(0,0,12,0)};
    readonly RadioButton shortcutHold=new(){Content="Hold to record",GroupName="RecordingShortcutMode",MinHeight=48};
    readonly PackIcon shortcutEditIcon=new(){Kind=PackIconKind.Pencil,Width=18,Height=18};
    Button shortcutRecheck=null!;
    ShortcutCapture? shortcutCapture;
    readonly Button readShortcutEdit;
    readonly Func<bool> focusReadShortcutRecorder;
    readonly ToggleButton readShortcutEnabled = Ui.Switch("Enable Read aloud shortcut");
    readonly WrapPanel readShortcutKeys=new(){VerticalAlignment=VerticalAlignment.Center};
    readonly TextBlock readShortcutAction=Ui.Text("",12,true);
    readonly PackIcon readShortcutIcon=new(){Kind=PackIconKind.Pencil,Width=18,Height=18};
    readonly TextBlock readShortcutHint = Ui.Text("", 12);
    bool capturingReadShortcut;

    FrameworkElement ShortcutSection(bool reading)
    {
        var toggle = reading ? readShortcutEnabled : shortcutEnabled;
        var keys = reading ? readShortcutKeys : shortcutKeys;
        var editor = reading ? readShortcutEdit : shortcutValue;
        var action = reading ? readShortcutAction : shortcutAction;
        var hint = reading ? readShortcutHint : shortcutCaptureHint;
        var caption = reading ? "Read aloud shortcut" : "Dictation shortcut";
        var panel=new StackPanel();var heading=new Grid{MinHeight=48};
        heading.ColumnDefinitions.Add(new(){Width=new(1,GridUnitType.Star)});heading.ColumnDefinitions.Add(new(){Width=GridLength.Auto});
        var enableLabel=Ui.Text("Enable",18,true);enableLabel.Margin=new(0,0,12,0);enableLabel.VerticalAlignment=VerticalAlignment.Center;
        var enabled=Ui.Row(enableLabel,toggle);enabled.VerticalAlignment=VerticalAlignment.Center;
        Grid.SetColumn(enabled,1);heading.Children.Add(enabled);
        var about=SettingsHelp.Create(caption,reading ? "Reads selected text aloud. Press the shortcut again to stop." : "Press to start/stop toggles recording. Hold to record starts when the full shortcut is down and finishes when a key is released. Modifier-only shortcuts can also overlap other app shortcuts. Wait for dictation to finish before changing its shortcut.");
        var title=Ui.Text(caption,18,true);title.Margin=new(0);title.VerticalAlignment=VerticalAlignment.Center;heading.Children.Add(title);panel.Children.Add(Ui.SettingRow(heading,about));
        AutomationProperties.SetName(toggle,reading ? "Enable Read aloud shortcut" : "Enable recording shortcut");
        var binding=new WrapPanel{Margin=new(0,4,0,0)};
        keys.Margin=new(0,0,4,0);binding.Children.Add(keys);binding.Children.Add(editor);binding.Children.Add(action);
        panel.Children.Add(binding);
        hint.SetResourceReference(TextBlock.ForegroundProperty,"Muted");
        panel.Children.Add(hint);
        if(!reading)
        {
            shortcutPress.SetResourceReference(Control.ForegroundProperty,"Ink");
            shortcutHold.SetResourceReference(Control.ForegroundProperty,"Ink");
            var modes=new WrapPanel();modes.Children.Add(shortcutPress);modes.Children.Add(shortcutHold);panel.Children.Add(modes);
            AutomationProperties.SetName(modes,"Recording shortcut behavior");
            AutomationProperties.SetName(shortcutPress,"Press to start or stop dictation");
            AutomationProperties.SetName(shortcutHold,"Hold shortcut to record, release to finish");
            panel.Children.Add(shortcut);
            shortcutRecheck=Ui.Button("Recheck shortcut",()=>{controller.RecheckShortcut();Refresh();});
            panel.Children.Add(shortcutRecheck);
        }
        return panel;
    }
    void UpdateShortcutOptions(bool synchronize=true)
    {
        if(synchronize){shortcutPress.IsChecked=controller.Settings.ShortcutMode==ShortcutMode.Toggle;shortcutHold.IsChecked=controller.Settings.ShortcutMode==ShortcutMode.Hold;}
        shortcutPress.IsEnabled=shortcutHold.IsEnabled=controller.Settings.EnableShortcut&&!controller.IsBusy;
        shortcutValue.IsEnabled=controller.Settings.EnableShortcut&&!controller.IsBusy;
        var warning=controller.Settings.EnableShortcut&&(controller.ShortcutMessage.Contains("TypeWhisper")||controller.ShortcutMessage.Contains("disabled")||controller.ShortcutMessage.Contains("release"));
        // A normal Hold hint also contains release; its mode radio already explains it.
        if(controller.ShortcutMessage.StartsWith("Hold "))warning=false;
        shortcut.Visibility=!shortcutCapturing&&warning?Visibility.Visible:Visibility.Collapsed;
        shortcutRecheck.Visibility=warning&&controller.ShortcutMessage.Contains("TypeWhisper")?Visibility.Visible:Visibility.Collapsed;
        var settings = controller.Settings;
        readShortcutEnabled.IsChecked = settings.EnableReadAloudShortcut;
        readShortcutEdit.IsEnabled = settings.EnableReadAloudShortcut && !controller.IsBusy;
        if(!shortcutCapturing && controller.ReadAloudShortcutConflict(settings) is { } conflict)
            readShortcutHint.Text=conflict;
    }
    void SaveShortcutMode(object sender,RoutedEventArgs e)
    {
        if(loading)return;
        var mode=ReferenceEquals(sender,shortcutHold)?ShortcutMode.Hold:ShortcutMode.Toggle;
        EndShortcutCapture();var value=Snapshot();value.ShortcutMode=mode;
        if (!SaveShortcutSettings(value)){loading=true;try{UpdateShortcutOptions();}finally{loading=false;}}
    }
    bool shortcutCapturing;
    string shortcutError="";

    void ConfigureShortcutCapture()
    {
        ConfigureShortcutButton(shortcutValue, false);
        ConfigureShortcutButton(readShortcutEdit, true);
        foreach(var action in new[]{shortcutAction, readShortcutAction})
        {
            action.Margin=new(8,0,0,0);
            action.VerticalAlignment=VerticalAlignment.Center;
            action.SetResourceReference(TextBlock.ForegroundProperty,"Accent");
        }
        foreach(var text in new[]{shortcutAction,shortcutCaptureHint,readShortcutAction,readShortcutHint})
        {
            var style=new Style(typeof(TextBlock),text.Style);
            style.Triggers.Add(new Trigger{Property=TextBlock.TextProperty,Value="",Setters={new Setter(VisibilityProperty,Visibility.Collapsed)}});text.Style=style;
        }
        shortcutPress.Checked+=SaveShortcutMode;shortcutHold.Checked+=SaveShortcutMode;
        shortcutEnabled.Unchecked+=(_,_)=>EndShortcutCapture();
        readShortcutEnabled.Checked += (_, _) => SaveReadShortcutEnabled(true);
        readShortcutEnabled.Unchecked += (_, _) => SaveReadShortcutEnabled(false);
        AutomationProperties.SetLiveSetting(readShortcutHint,AutomationLiveSetting.Polite);
        AutomationProperties.SetLiveSetting(shortcutCaptureHint,AutomationLiveSetting.Polite);
        Deactivated+=(_,_)=>EndShortcutCapture();
        Closed+=(_,_)=>EndShortcutCapture();
    }

    void ConfigureShortcutButton(Button button, bool reading)
    {
        button.SetResourceReference(StyleProperty,"Md3IconButton");
        button.Width=button.Height=button.MinHeight=button.MinWidth=48;
        button.Margin=new(0);
        button.Content=reading ? readShortcutIcon : shortcutEditIcon;
        button.LostKeyboardFocus+=(_,_)=>{ if (capturingReadShortcut == reading) EndShortcutCapture(); };
        button.PreviewKeyDown+=(_,e)=>
        {
            if(!shortcutCapturing)return;
            var key=e.Key==Key.System?e.SystemKey:e.Key;
            if(key==Key.Tab){EndShortcutCapture();return;}
            e.Handled=true;ProcessShortcutKey(key,true);
        };
        button.PreviewKeyUp+=(_,e)=>
        {
            if(!shortcutCapturing)return;
            var key=e.Key==Key.System?e.SystemKey:e.Key;
            if(key==Key.Tab)return;
            e.Handled=true;ProcessShortcutKey(key,false);
        };
    }

    void SaveReadShortcutEnabled(bool enabled)
    {
        if (loading || controller.Settings.EnableReadAloudShortcut == enabled) return;
        EndShortcutCapture();
        var value = Snapshot();
        value.EnableReadAloudShortcut = enabled;
        if (!SaveShortcutSettings(value)) UpdateShortcutOptions();
    }

    bool SaveShortcutSettings(Settings value)
    {
        var conflict = controller.ReadAloudShortcutConflict(value);
        if (conflict is null) return Persist(value);
        shortcutError = conflict;
        UpdateSaveStatus();
        return false;
    }

    void ToggleShortcutCapture(bool reading = false)
    {
        if (shortcutCapturing) EndShortcutCapture();
        else BeginShortcutCapture(reading);
    }
    void BeginShortcutCapture(bool reading = false)
    {
        if(shortcutCapturing)return;
        shortcutCaptureHint.Text=readShortcutHint.Text="";
        var hint = reading ? readShortcutHint : shortcutCaptureHint;
        if (!(reading ? focusReadShortcutRecorder() : focusShortcutRecorder()))
        { hint.Text = "Activate this window, then select the pencil."; return; }
        if (!controller.SetShortcutCapture(true))
        { hint.Text = "Wait for dictation to finish before changing its shortcut."; return; }
        capturingReadShortcut = reading;
        shortcutCapturing=true;shortcutCapture=new();shortcutError="";
        hint.Text="Press keys, then release to save. Esc cancels.";
        RefreshShortcutPresentation();UpdateSaveStatus();
    }
    void EndShortcutCapture()
    {
        if(!shortcutCapturing)return;
        shortcutCapturing=false;shortcutCapture=null;controller.SetShortcutCapture(false);shortcutError="";
        shortcutCaptureHint.Text=readShortcutHint.Text="";
        RefreshShortcutPresentation();UpdateSaveStatus();
    }
    void RefreshShortcutPresentation()
    {
        var recording = shortcutCapturing && !capturingReadShortcut;
        var reading = shortcutCapturing && capturingReadShortcut;
        UpdateShortcutEditor(shortcutKeys,shortcutValue,shortcutAction,shortcutEditIcon,recording,
            controller.Settings.Shortcut,"recording");
        UpdateShortcutEditor(readShortcutKeys,readShortcutEdit,readShortcutAction,readShortcutIcon,reading,
            controller.Settings.ReadAloudShortcut,"Read aloud");
        if(shortcutCapturing)
        {
            var hint=reading ? readShortcutHint : shortcutCaptureHint;
            hint.Text=shortcutError.Length>0 ? shortcutError : "Press keys, then release to save. Esc cancels.";
        }
        shortcut.Text=recording?"Current shortcut: "+controller.Settings.Shortcut:controller.ShortcutMessage;
        UpdateShortcutOptions(false);
    }

    void UpdateShortcutEditor(WrapPanel keys,Button button,TextBlock action,PackIcon icon,bool listening,
        string saved,string name)
    {
        var value=listening ? shortcutCapture?.Preview??"" : saved;
        action.Text=listening?"Listening…":"";
        icon.Kind=listening?PackIconKind.Close:PackIconKind.Pencil;
        button.ToolTip=listening?"Cancel shortcut capture":$"Change {name} shortcut";
        AutomationProperties.SetName(button,listening?$"Cancel {name} shortcut capture. {value}":
            $"Change {name} shortcut. Current: {value}");
        if(Equals(keys.Tag,value))return;
        keys.Tag=value;
        keys.Children.Clear();
        if(value.Length==0)
        {
            var prompt=Ui.Text("Press keys…");prompt.Margin=new(0);keys.Children.Add(prompt);
        }
        else
        {
            foreach(var keyName in value.Split('+',StringSplitOptions.RemoveEmptyEntries))
            {
                var part=new StackPanel{Orientation=Orientation.Horizontal};
                if(keys.Children.Count>0)
                {var plus=Ui.Text("+",12);plus.Margin=new(6,0,6,0);plus.VerticalAlignment=VerticalAlignment.Center;part.Children.Add(plus);}
                var label=Ui.Text(keyName,13,true);label.Margin=new(0);label.HorizontalAlignment=HorizontalAlignment.Center;label.VerticalAlignment=VerticalAlignment.Center;
                var cap=new Border{Tag="ShortcutKey",Child=label,CornerRadius=new(4),BorderThickness=new(1),Padding=new(8,3,8,3),MinWidth=32,MinHeight=30};
                cap.SetResourceReference(Border.BackgroundProperty,"SurfaceContainerHigh");cap.SetResourceReference(Border.BorderBrushProperty,"InputBorder");part.Children.Add(cap);keys.Children.Add(part);
            }
        }

    }
    void ProcessShortcutKey(Key key,bool pressed)
    {
        if(!shortcutCapturing)return;
        if(pressed&&shortcutCapture?.Complete==true){shortcutCapture=new();shortcutError="";UpdateSaveStatus();}
        var result=shortcutCapture!.Update(KeyInterop.VirtualKeyFromKey(key),pressed);
        RefreshShortcutPresentation();
        if(!result.Complete)return;
        if(result.Cancelled){EndShortcutCapture();shortcutCaptureHint.Text="";return;}
        if (result.Shortcut is null || (capturingReadShortcut && result.Shortcut.Key == 0))
        {
            shortcutError = result.Shortcut is null ? result.Error : "Use a modifier and a key for Read aloud.";
            RefreshShortcutPresentation();
            UpdateSaveStatus();
            return;
        }
        var value = Snapshot();
        if (capturingReadShortcut) value.ReadAloudShortcut = result.Shortcut.ToString();
        else value.Shortcut = result.Shortcut.ToString();
        if (SaveShortcutSettings(value)) EndShortcutCapture();
        else RefreshShortcutPresentation();
    }
}
