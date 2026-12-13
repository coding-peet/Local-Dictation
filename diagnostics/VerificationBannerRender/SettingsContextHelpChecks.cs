using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using LocalDictation.App;
using LocalDictation.App.Views;
using LocalDictation.App.Services;
using LocalDictation.Core;

static class SettingsContextHelpChecks
{
    const BindingFlags Fields=BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic;
    static T Get<T>(object target,string name)=>(T)target.GetType().GetField(name,Fields)!.GetValue(target)!;
    static void Set(object target,string name,object? value)=>target.GetType().GetField(name,Fields)!.SetValue(target,value);
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException(message);}
    static IEnumerable<T> Find<T>(DependencyObject root) where T:DependencyObject
    {if(root is T item)yield return item;for(var i=0;i<VisualTreeHelper.GetChildrenCount(root);i++)foreach(var child in Find<T>(VisualTreeHelper.GetChild(root,i)))yield return child;}
    public static void Run(string output,List<string> checks)
    {
        foreach(var theme in new[]{"Light","Dark"})
        {
            ThemeManager.Apply(theme);
            var owner=ReviewWorkflowChecks.Controller(output,new ReviewDocument());
            var models=owner.Models.Select(m=>m with {LiveSupported=true,LiveReady=false}).ToList();Set(owner,"<Models>k__BackingField",models);
            var ctor=typeof(SettingsWindow).GetConstructor(Fields,null,[typeof(AppController),typeof(bool)],null)!;
            var window=(SettingsWindow)ctor.Invoke([owner,false]);
            try
            {
                GeneralStartupChecks.UseOfflineBridgePreferences(window);
                var root=(FrameworkElement)window.Content;
                root.Measure(new Size(1040,760));root.Arrange(new Rect(0,0,1040,760));root.UpdateLayout();SettingsHelpChecks.SettleForRender(root);
                var about=Find<Button>(root).SingleOrDefault(b=>AutomationProperties.GetName(b)=="About Preferred Auto languages");
                Require(about!=null,"Preferred Auto languages has no local explanation icon.");
                var help=AutomationProperties.GetHelpText(about!);
                Require(help.Contains("Auto")&&help.Contains("active model")&&help.Contains("several seconds"),"The local language help omits Auto behavior or live preview latency.");
                var qualifier=Find<TextBlock>(root).SingleOrDefault(t=>t.Text=="(supported by installed models)");
                var label=Find<TextBlock>(root).Single(t=>t.Text=="Preferred Auto languages");
                Require(qualifier!=null&&qualifier.FontSize<label.FontSize,"Installed-model qualifier is not smaller supporting text.");
                Require(qualifier!.Foreground is SolidColorBrush muted&&((SolidColorBrush)Application.Current.FindResource("Muted")).Color==muted.Color,"Installed-model qualifier is not muted.");
                Require(Get<TextBlock>(window,"modelStatus").Text!="Live preview latency may be several seconds.","Latency guidance still occupies a permanent paragraph.");
                var record=Get<Button>(window,"record");Require(record.Content?.ToString()=="Record"&&record.ToolTip?.ToString()?.Contains("Review")==true,"The main Record action retains its technical banner label or lacks its Review explanation.");
                var run=RuntimeHelpers.GetUninitializedObject(typeof(AppController).GetNestedType("Run",BindingFlags.NonPublic)!);Set(run,"Recording",true);Set(owner,"active",run);
                typeof(SettingsWindow).GetMethod("Refresh",Fields,null,Type.EmptyTypes,null)!.Invoke(window,null);
                Require(record.Content?.ToString()=="Stop","The global action does not reflect active recording.");Set(owner,"active",null);
                typeof(SettingsWindow).GetMethod("Refresh",Fields,null,Type.EmptyTypes,null)!.Invoke(window,null);
                foreach(var width in new[]{640,1040})
                {
                    root.Measure(new Size(width,760));root.Arrange(new Rect(0,0,width,760));root.UpdateLayout();SettingsHelpChecks.SettleForRender(root);
                    var image=new RenderTargetBitmap(width,760,96,96,PixelFormats.Pbgra32);image.Render(root);
                    var encoder=new PngBitmapEncoder();encoder.Frames.Add(BitmapFrame.Create(image));using var file=File.Create(Path.Combine(output,$"dictation-help-{theme}-{width}.png"));encoder.Save(file);
                }
                var shell=(MainWindowShell)window.Content;
                // Keep layout checks independent of the signed-in Codex catalog.
                Get<Expander>(window,"palaAdvanced").IsExpanded=true;
                Get<Expander>(window,"dictationAdvanced").IsExpanded=true;Get<Expander>(window,"serviceAdvanced").IsExpanded=true;
                foreach(var page in new[]{MainSection.Dictation,MainSection.General,MainSection.Connections})foreach(var width in new[]{640,1040})
                {
                    shell.Navigation.SelectedIndex=(int)page;
                    root.Measure(new Size(width,760));root.Arrange(new Rect(0,0,width,760));root.UpdateLayout();SettingsHelpChecks.SettleForRender(root);
                    Rect Bounds(FrameworkElement element)=>element.TransformToAncestor(root).TransformBounds(new Rect(element.RenderSize));
                    FrameworkElement helpScope=shell.PageHost;
                    if(page==MainSection.Connections)
                    {
                        var transcriptionRow=(FrameworkElement)Get<ComboBox>(window,"palaBridgeModel").Parent;
                        helpScope=(FrameworkElement)transcriptionRow.Parent;
                    }
                    var buttons = page == MainSection.Connections
                        ? ((Panel)helpScope).Children.OfType<Grid>().SelectMany(row => row.Children.OfType<Button>())
                        : Find<Button>(helpScope);
                    var icons=buttons.Where(button=>AutomationProperties.GetName(button).StartsWith("About ")).ToArray();
                    Require(icons.Length>=3,"Settings page lost its contextual help controls.");
                    var helpLeft=icons.Min(icon=>Bounds(icon).Left);
                    Require(icons.All(icon=>Math.Abs(Bounds(icon).Left-helpLeft)<1),$"Settings help icons do not share one rightmost column on {page} at {width} DIPs: {string.Join(", ",icons.Select(icon=>$"{AutomationProperties.GetName(icon)}={Bounds(icon).Left:F1}"))}");
                    var fields=page switch
                    {
                        MainSection.Dictation=>new[]{"microphone","primary","language","afterRecording","preferredLanguages","live","insert","privateNext","verify","dictionaryHints","dictionaryCorrections","resetCompatibility"},
                        MainSection.General=>new[]{"startWithWindows","theme","shortcutEnabled","shortcutKeys","historyRetention"},
                        _=>new[]{"palaIntegration","palaBridgeModel","palaSpeechModel","palaKuboModel","palaKuboEffort","palaBridgeAutoStart"}
                    };
                    if(page==MainSection.Connections)
                    {
                        var model=Get<ComboBox>(window,"palaKuboModel");
                        var effort=Get<ComboBox>(window,"palaKuboEffort");
                        var sharedHelp=icons.Where(icon=>AutomationProperties.GetName(icon).Equals("About Transcript processing")).ToArray();
                        Require(sharedHelp.Length==1,"Kubo model and reasoning effort must share a single help button.");
                        var text=AutomationProperties.GetHelpText(sharedHelp[0]);
                        Require(text.Contains("model")&&text.Contains("reasoning")&&text.Contains("High"),"Shared Kubo help must explain both choices.");
                        Require(Math.Abs(Bounds(model).Top-Bounds(effort).Top)<1&&Bounds(model).Right<Bounds(effort).Left,
                            "Kubo model and reasoning effort must stay side by side.");
                    }
                    foreach(var field in fields)
                    {
                        var element=Get<FrameworkElement>(window,field);
                        if(element.Visibility==Visibility.Collapsed)continue;
                        Require(Bounds(element).Right<=helpLeft-7.9,"Setting content extends into the help column: "+field);
                    }
                    var bitmap=new RenderTargetBitmap(width,760,96,96,PixelFormats.Pbgra32);bitmap.Render(root);
                    var encoder=new PngBitmapEncoder();encoder.Frames.Add(BitmapFrame.Create(bitmap));using var file=File.Create(Path.Combine(output,$"settings-help-column-{(int)page}-{theme}-{width}.png"));encoder.Save(file);
                }
                checks.Add("Aligned rightmost help column and content boundaries on Dictation, General and Kubo Note settings, narrow/wide "+theme);
                Require(new System.Windows.Interop.WindowInteropHelper(window).Handle==0,"Context help checks created a native window.");
                checks.Add("local Auto/language/latency help, quiet qualifier and Record/Stop copy "+theme);
            }
            finally{Set(owner,"active",null);window.Close();}
        }
    }
}
