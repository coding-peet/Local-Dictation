using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Interop;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Shapes;
using LocalDictation.App.Services;
using LocalDictation.Core;
using MaterialDesignThemes.Wpf;

namespace LocalDictation.App.Views;

/// <summary>Focus-neutral recording controls. Review and transcript editing have their own window.</summary>
public sealed class BannerWindow : Window
{
    readonly AppController controller;
    readonly TextBlock state=Ui.Text(""),timer=Ui.Text("",12),preview=Ui.Text("",14),model=Ui.Text("",11);
    readonly ScrollViewer previewScroll;
    readonly Button action,cancel,language;
    readonly Border outer,cloud;
    static readonly int[] WaveHeights = [3, 8, 15, 7, 12, 5, 3];
    const double WavePeak = 15, QuietWaveHeight = 16, LoudWaveHeight = 32, StaticWaveHeight = 20;
    readonly Rectangle[] bars = new Rectangle[WaveHeights.Length];
    bool waveRecording;
    bool showingPreview;
    readonly BannerDrag drag;

    public BannerWindow(AppController controller)
    {
        this.controller=controller;Title="Local Dictation recording";
        drag=new BannerDrag(this,()=>controller.BannerAnchorWindow);
        Width=392;Height=88;WindowStyle=WindowStyle.None;ResizeMode=ResizeMode.NoResize;
        var exposeTestBanner=Environment.GetEnvironmentVariable("LOCAL_DICTATION_TEST_BANNER_WINDOW")=="1";
        ShowInTaskbar=exposeTestBanner;ShowActivated=false;Topmost=true;
        AllowsTransparency=true;Background=Brushes.Transparent;
        SetResourceReference(FrameworkElement.StyleProperty,"CloudBannerWindow");
        // Blur only the decorative surface; the content and interaction targets stay sharp.
        cloud=Ui.BannerCloud();
        cloud.Height=64;
        Ui.BindCapsule(cloud);
        outer=new Border{Margin=new(12),Height=64,Padding=new(16,8,8,8),Background=Brushes.Transparent};
        var main=new Grid{Height=48};
        foreach(var width in new[]{new GridLength(40),new GridLength(1,GridUnitType.Star),GridLength.Auto,GridLength.Auto})main.ColumnDefinitions.Add(new(){Width=width});
        var wave=new StackPanel{Orientation=Orientation.Horizontal,Height=36,VerticalAlignment=VerticalAlignment.Center};
        for (var i = 0; i < bars.Length; i++)
        {
            bars[i] = new Rectangle
            {
                Width = 3, Height = StaticWaveHeight * WaveHeights[i] / WavePeak,
                RadiusX = 1.5, RadiusY = 1.5, Margin = new(0, 0, 2, 0),
                VerticalAlignment = VerticalAlignment.Center
            };
            bars[i].SetResourceReference(Shape.FillProperty, "Muted");
            wave.Children.Add(bars[i]);
        }
        main.Children.Add(wave);
        var copy=new StackPanel{VerticalAlignment=VerticalAlignment.Center,Margin=new(8,0,8,0)};
        state.FontSize=14;state.FontWeight=FontWeights.Medium;state.TextWrapping=TextWrapping.NoWrap;state.TextTrimming=TextTrimming.CharacterEllipsis;state.Margin=new(0);
        timer.SetResourceReference(TextBlock.ForegroundProperty,"Muted");timer.Margin=new(0,4,0,0);timer.TextWrapping=TextWrapping.NoWrap;timer.TextTrimming=TextTrimming.CharacterEllipsis;
        var headline=new Grid();headline.ColumnDefinitions.Add(new(){Width=GridLength.Auto});headline.ColumnDefinitions.Add(new(){Width=new(1,GridUnitType.Star)});
        model.Margin=new(8,0,0,0);model.VerticalAlignment=VerticalAlignment.Center;model.TextAlignment=TextAlignment.Right;
        model.TextWrapping=TextWrapping.NoWrap;model.TextTrimming=TextTrimming.CharacterEllipsis;model.Focusable=false;
        model.SetResourceReference(TextBlock.ForegroundProperty,"Muted");
        System.Windows.Automation.AutomationProperties.SetName(model,"Active transcription model");
        headline.Children.Add(state);Grid.SetColumn(model,1);headline.Children.Add(model);
        System.Windows.Automation.AutomationProperties.SetName(timer,"Elapsed time and input language");
        copy.Children.Add(headline);copy.Children.Add(timer);
        language=Ui.Button("Change input language",CenterAction);
        language.Content=copy;language.Focusable=false;language.Height=48;language.MinWidth=0;language.Padding=new(0);language.Margin=new(0);
        language.HorizontalAlignment=HorizontalAlignment.Stretch;language.HorizontalContentAlignment=HorizontalAlignment.Stretch;language.ToolTip="Change language and reprocess this recording";
        Grid.SetColumn(language,1);main.Children.Add(language);
        drag.Attach(wave,"Drag to move the recording banner");
        drag.Attach(state,"Drag to move the recording banner",CenterAction);
        drag.Attach(model,"Drag to move the recording banner",CenterAction);
        action=Ui.IconButton(PackIconKind.Stop,"Finish recording",MainAction);action.Focusable=false;
        Grid.SetColumn(action,2);main.Children.Add(action);
        cancel=Ui.IconButton(PackIconKind.Close,"Cancel dictation or hide result",controller.Cancel);cancel.Focusable=false;
        Grid.SetColumn(cancel,3);main.Children.Add(cancel);
        preview.FontSize=14;preview.LineHeight=20;preview.Margin=new(0);preview.Focusable=false;
        preview.TextWrapping=TextWrapping.Wrap;preview.TextTrimming=TextTrimming.None;
        System.Windows.Automation.AutomationProperties.SetName(preview,"First transcript preview");
        System.Windows.Automation.AutomationProperties.SetHelpText(preview,"Read only while verification runs. Insert directly uses the validated original cursor after comparison and any wording choices. Preview first opens Review for explicit Insert.");
        previewScroll=new ScrollViewer{Content=preview,Height=80,MaxHeight=80,Margin=new(0,8,8,0),
            VerticalScrollBarVisibility=ScrollBarVisibility.Auto,HorizontalScrollBarVisibility=ScrollBarVisibility.Disabled,
            Focusable=false,IsTabStop=false,Visibility=Visibility.Collapsed};
        var body=new StackPanel();body.Children.Add(main);body.Children.Add(previewScroll);outer.Child=body;
        var layers=new Grid{Background=Brushes.Transparent,ClipToBounds=true};layers.Children.Add(cloud);layers.Children.Add(outer);Content=layers;
        SourceInitialized+=(_,_)=>
        {
            var helper=new WindowInteropHelper(this);
            var style=GetWindowLongPtr(helper.Handle,-20)|0x08000000; // WS_EX_NOACTIVATE is never removed.
            style=exposeTestBanner?(style&~0x80)|0x40000:style|0x80;
            SetWindowLongPtr(helper.Handle,-20,style);controller.SetRecordingControlWindow(helper.Handle);
            HwndSource.FromHwnd(helper.Handle).AddHook((nint hwnd,int msg,nint wp,nint lp,ref bool handled)=>
            {if(msg==0x21){handled=true;return 3;}if(msg==0x2E0)Dispatcher.InvokeAsync(Position);return 0;});
        };
        Loaded+=(_,_)=>Position();controller.Changed+=Refresh;
        Closed+=(_,_)=>controller.Changed-=Refresh;
    }
    void CenterAction()
    {
        if (!controller.IsBusy && controller.BannerReview is {} review)
        {
            if (!controller.IsApplyingReview) controller.OpenReview(review);
        }
        else if (controller.CanChangeInputLanguage) controller.ShowInputLanguage();
    }

    void MainAction()
    {
        if(controller.IsRecording){controller.Stop();return;}
        if(controller.IsBusy||controller.IsApplyingReview)return;
        if(controller.BannerReview is {CanInsert:true})_=controller.ApplyBannerReviewAtSelectedCursor();
        else if(controller.BannerReview is {} review)controller.OpenReview(review);
    }
    void Position()=>drag.Position();

    public void Refresh()
    {
        RefreshContent();
        if(controller.ShowBanner){if(!IsVisible)Show();Position();}else Hide();
    }
    void RefreshContent()
    {
        var review=controller.BannerReview;
        var previewText=controller.VerificationPreviewText;
        var showPreview=previewText.Length>0;
        if(showPreview!=showingPreview)
        {
            showingPreview=showPreview;
            Width=showPreview?456:392;Height=showPreview?176:88;
            cloud.Height=outer.Height=showPreview?152:64;
            // The expanded transcript surface is a compact MD3 card; controls keep
            // their own true capsule geometry and the decorative edge still fades.
            if(showPreview)cloud.SetResourceReference(Border.CornerRadiusProperty,"ShapeLarge");
            else Ui.BindCapsule(cloud);
        }
        preview.Text=previewText;previewScroll.Visibility=showPreview?Visibility.Visible:Visibility.Collapsed;
        state.Text=controller.IsRecording?"Recording":controller.IsVerifying?"Verifying…":controller.IsBusy?"Finishing…":review is {CanInsert:true}?(controller.BannerPasteUnconfirmed?"Paste sent":"Text ready"):review!=null?"Review needed":controller.StateLabel=="Unavailable"?"Interrupted":controller.StateLabel;
        model.Text=(controller.IsPrivateSession?"Private · ":"")+controller.BannerModelLabel;model.ToolTip=controller.BannerModelDetails;
        System.Windows.Automation.AutomationProperties.SetHelpText(model,controller.BannerModelDetails);
        var opensReview = !controller.IsBusy && review != null;
        timer.Text=showPreview||controller.IsRecording||controller.IsBusy?controller.ElapsedLabel:opensReview?(controller.BannerPasteUnconfirmed?"Check destination":"Open Review"):"";
        if(controller.CanChangeInputLanguage)timer.Text+=" · "+controller.InputLanguageLabel;
        language.IsEnabled=opensReview?!controller.IsApplyingReview:controller.CanChangeInputLanguage;
        language.ToolTip=opensReview?"Open Review":"Change language and reprocess this recording";
        System.Windows.Automation.AutomationProperties.SetName(language,opensReview?"Open Review":"Change input language");
        var insert=!controller.IsBusy&&review is {CanInsert:true}&&!controller.IsApplyingReview;
        var pending=!controller.IsBusy&&review!=null&&!controller.IsApplyingReview;
        if(pending)
        {
            action.SetResourceReference(FrameworkElement.StyleProperty,"Md3TextButton");action.Content=insert?"Insert":"Review";
            action.Width=double.NaN;action.Height=48;action.MinWidth=56;action.Padding=new(8);action.Margin=new(0);
        }
        else
        {
            action.SetResourceReference(FrameworkElement.StyleProperty,"Md3IconButton");
            action.Content=new PackIcon{Kind=PackIconKind.Stop,Width=20,Height=20};
            action.ClearValue(WidthProperty);action.ClearValue(HeightProperty);action.ClearValue(MinWidthProperty);action.ClearValue(Control.PaddingProperty);action.ClearValue(MarginProperty);
        }
        action.IsEnabled=controller.IsRecording||pending;action.Visibility=controller.IsRecording||controller.IsBusy||pending?Visibility.Visible:Visibility.Collapsed;
        var actionLabel=insert?"Insert completed dictation":pending?"Open dictation review":"Finish recording";action.ToolTip=actionLabel;
        System.Windows.Automation.AutomationProperties.SetName(action,actionLabel);
        cancel.IsEnabled=!controller.IsApplyingReview;
        UpdateWave(SystemParameters.ClientAreaAnimation);
    }

    void UpdateWave(bool motionEnabled)
    {
        var recording = controller.IsRecording;
        if (recording != waveRecording)
        {
            waveRecording = recording;
            foreach (var bar in bars)
                bar.SetResourceReference(Shape.FillProperty, recording ? "Recording" : "Muted");
        }

        var height = StaticWaveHeight;
        if (recording && motionEnabled)
            height = QuietWaveHeight + (LoudWaveHeight - QuietWaveHeight) * Math.Clamp(controller.Level * 6, 0, 1);
        for (var i = 0; i < bars.Length; i++)
            bars[i].Height = height * WaveHeights[i] / WavePeak;
    }
    [DllImport("user32.dll",EntryPoint="GetWindowLongPtrW")] static extern nint GetWindowLongPtr(nint hwnd,int index);
    [DllImport("user32.dll",EntryPoint="SetWindowLongPtrW")] static extern nint SetWindowLongPtr(nint hwnd,int index,nint value);
}
