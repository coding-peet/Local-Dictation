using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Text.Json;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using LocalDictation.App;
using LocalDictation.App.Services;
using LocalDictation.App.Views;
using LocalDictation.Core;

static class HistoryIntegrationChecks
{
    const BindingFlags Fields=BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic;
    static void Set(object target,string name,object? value)=>target.GetType().GetField(name,Fields)!.SetValue(target,value);
    static void Property(object target,string name,object? value)=>Set(target,"<"+name+">k__BackingField",value);
    static void Require(bool condition,string message){if(!condition)throw new InvalidOperationException(message);}
    static IEnumerable<T> Find<T>(DependencyObject parent) where T:DependencyObject
    {if(parent is T found)yield return found;for(var i=0;i<VisualTreeHelper.GetChildrenCount(parent);i++)foreach(var child in Find<T>(VisualTreeHelper.GetChild(parent,i)))yield return child;}
    public static void Run(string output,List<string> checks)
    {
        var original=ThemeManager.Choice;
        try
        {
            foreach(var theme in new[]{"Light","Dark"})
            {
                ThemeManager.Apply(theme);
                Run(theme,output,checks);
            }
        }
        finally{ThemeManager.Apply(original);}
    }
    public static void Run(string theme,string output,List<string> checks)
    {
        var controller=(AppController)RuntimeHelpers.GetUninitializedObject(typeof(AppController));
        Set(controller,"inserting",new HashSet<string>());
        var directory=TestStores.Create(output,"synthetic-history");
        var store=new HistoryStore(directory);
        var speech=new ReadAloudHistoryStore(Path.Combine(directory,"speech"));
        Property(controller,"SpeechHistory",speech);
        var first=new ReviewDocument{PrimaryModel="example/local-model",Language="en",RequestedLanguage="en"};
        first.SetPrimary(string.Concat(Enumerable.Repeat("Synthetic review notes. The selected recording stays in the main History page. ",120)));
        var second=new ReviewDocument{PrimaryModel="example/local-model",Created=first.Created.AddMinutes(-1)};
        second.SetPrimary("An earlier synthetic dictation.");
        var pcm=new byte[32000*4];for(var i=0;i<pcm.Length/2;i++)BitConverter.GetBytes((short)(Math.Sin(i*.06)*15000)).CopyTo(pcm,i*2);
        store.Add(first,pcm);store.Add(second,pcm);
        for(var i=2;i<20;i++)
        {
            var old=new ReviewDocument{PrimaryModel="example/local-model",Created=first.Created.AddMinutes(-i)};
            old.SetPrimary("Earlier synthetic recording with a wrapped label for a complete twenty-item history.");store.Add(old,pcm);
        }
        Set(controller,"historyStore",store);Property(controller,"History",store.Load());
        var pending=new PendingReviews(new ReviewStore(Path.Combine(directory,"pending")));Set(controller,"pending",pending);pending.Save(first);
        // Only invoke the real page factory: never construct SettingsWindow, enumerate
        // microphones, install hooks, create HWNDs, or touch the actual user's history.
        var settings=(SettingsWindow)RuntimeHelpers.GetUninitializedObject(typeof(SettingsWindow));Set(settings,"controller",controller);
        var navigation=new ListBox{ItemsSource=Enumerable.Range(0,6),SelectedIndex=(int)MainSection.History};
        Set(settings,"navigation",navigation);
        var tabs=(TabControl)typeof(SettingsWindow).GetMethod("HistoryPage",Fields)!.Invoke(settings,null)!;
        Require(tabs.Items.OfType<TabItem>().Select(t=>t.Header).SequenceEqual(new[]{"Dictation","Read aloud"}),
            "History must keep dictation and saved speech in separate tabs.");
        var page=(HistoryPanel)((TabItem)tabs.Items[0]).Content;
        using var archive=(IDisposable)((TabItem)tabs.Items[1]).Content;
        try
        {
            void Activate(bool active)=>typeof(SettingsWindow).GetMethod("UpdateActiveHistory",Fields)!
                .Invoke(settings,[active?(int)MainSection.History:-1]);
            Layout(tabs,760,560);
            var headers=tabs.Items.OfType<TabItem>().ToArray();
            var selectedContent=(ContentPresenter)tabs.Template.FindName("PART_SelectedContentHost",tabs);
            Require(headers.All(header=>header.ActualWidth>=370)&&
                Math.Abs(headers[0].ActualWidth-headers[1].ActualWidth)<1&&
                selectedContent.TranslatePoint(new Point(),tabs).Y-headers[0].ActualHeight>=12,
                "History category buttons should share the page width and keep room below.");
            checks.Add("full-width History category buttons and content gap "+theme);
            tabs.SelectedIndex=1;
            Layout(tabs,760,560);
            var archivePage=(FrameworkElement)archive;
            Require(Find<TextBlock>(archivePage).Any(x=>x.Text.StartsWith("Use Save to History")),
                "An empty archive did not explain the manual save action.");
            var wave=new byte[44+48000];
            Convert.FromHexString("52494646A4BB000057415645666D74201000000001000100C05D000080BB0000020010006461746180BB0000").CopyTo(wave,0);
            for(var i=0;i<24000;i++)
            {
                var pattern=i/320%16;
                var energy=pattern<3 ? 0 : 800+pattern*350;
                System.Buffers.Binary.BinaryPrimitives.WriteInt16LittleEndian(
                    wave.AsSpan(44+i*2,2), (short)(Math.Sin(i*.11)*energy));
            }
            var reading=Guid.NewGuid();
            const string sourceText = "Prvý riadok čítaného textu.\nDruhý riadok so slovenskou diakritikou.";
            speech.Save(reading,new("supertonic-3","sk","F1",1),wave,sourceText);
            ((Action?)typeof(AppController).GetField("SpeechHistoryChanged",Fields)!.GetValue(controller))?.Invoke();
            Layout(tabs,760,560);
            var savedText=Find<TextBox>(archivePage).Single(box=>System.Windows.Automation.AutomationProperties.GetName(box)=="Text read aloud");
            Require(savedText.IsReadOnly && savedText.Text==sourceText,
                "The Read aloud archive did not display the matching source text.");
            var archivedPlayer=Find<HistoryAudioPlayerControl>(archivePage).Single();
            var wavExport=Find<Button>(archivePage).Single(b=>System.Windows.Automation.AutomationProperties.GetName(b)=="Save as WAV");
            Require(Find<ListBox>(archivePage).Single().Items.Count==1&&archivedPlayer.HasAudio&&wavExport.Visibility==Visibility.Visible&&
                Find<TextBlock>(archivedPlayer).Any(t=>t.Text=="00:00 / 00:01"),
                "Saved speech did not refresh the list, load a 24 kHz WAV or offer export.");
            Save(tabs,760,560,Path.Combine(output,"read-aloud-history-"+theme+".png"));

            var readingList=Find<ListBox>(archivePage).Single();
            var renderAction=Find<Button>(archivePage).Single(b=>b.Content?.ToString()=="Read with another model…");
            var alternate=new SpeechModelInfo{Id="piper-lili",Name="Piper Lili",Installed=true,Languages=["sk"],Voices=[new("lili","Lili")]};
            Set(archive,"loadModels",(Func<Task<SpeechModelInfo[]>>)(() => Task.FromResult(new[]{
                alternate,
                new SpeechModelInfo{Id="supertonic-3",Installed=true,Languages=["sk"],Voices=[new("F1","F1")]},
                new SpeechModelInfo{Id="english",Installed=true,Languages=["en"],Voices=[new("sample","Sample")]}
            })));
            var rendered=0;
            Set(archive,"playReading",(Func<string,SpeechPreferences,Task>)((text,settings)=>
            {
                Require(text==sourceText&&settings==new SpeechPreferences("piper-lili","sk","lili",1),
                    "Re-synthesis lost the text, language, speed, model or selected voice.");
                rendered++;
                return Task.CompletedTask;
            }));
            renderAction.RaiseEvent(new RoutedEventArgs(System.Windows.Controls.Primitives.ButtonBase.ClickEvent));
            Layout(tabs,760,560);
            var altModels=(ComboBox)archive.GetType().GetField("models",Fields)!.GetValue(archive)!;
            Require(altModels.Items.Count==1&&ReferenceEquals(altModels.SelectedItem,alternate),
                "The render picker does not limit the choices to compatible alternate models.");
            var playAlt=(Button)archive.GetType().GetField("play",Fields)!.GetValue(archive)!;
            playAlt.RaiseEvent(new RoutedEventArgs(System.Windows.Controls.Primitives.ButtonBase.ClickEvent));
            Require(rendered==1&&archivedPlayer.HasAudio&&speech.Load().Count==1,
                "Playing another model removed the original audio or wrote a new entry without consent.");

            var audioOnly=Guid.NewGuid();
            speech.Save(audioOnly,new("piper-lili","sk","lili",1),wave);
            ((Action?)typeof(AppController).GetField("SpeechHistoryChanged",Fields)!.GetValue(controller))?.Invoke();
            Layout(tabs,760,560);
            var search=Find<TextBox>(archivePage).Single(box=>System.Windows.Automation.AutomationProperties.GetName(box)=="Search saved readings");
            var selectedReading=readingList.SelectedItem;
            var searchModel=(ComboBox)archive.GetType().GetField("readingModel",Fields)!.GetValue(archive)!;
            var searchLanguage=(ComboBox)archive.GetType().GetField("readingLanguage",Fields)!.GetValue(archive)!;
            var searchVoice=(ComboBox)archive.GetType().GetField("readingVoice",Fields)!.GetValue(archive)!;
            var filterSurface=(Border)archive.GetType().GetField("readingFilterSurface",Fields)!.GetValue(archive)!;
            var savedFrom=(DatePicker)archive.GetType().GetField("savedFrom",Fields)!.GetValue(archive)!;
            var savedTo=(DatePicker)archive.GetType().GetField("savedTo",Fields)!.GetValue(archive)!;
            void Apply() => archive.GetType().GetMethod("ApplyReadingFilter",Fields)!.Invoke(archive,null);

            search.Text="cITANEHO diakritikou";
            Require(readingList.Items.Count==1&&Equals(readingList.SelectedItem,selectedReading)&&archivedPlayer.HasAudio,
                "Search did not match the full saved text without accents and preserve the selected audio.");
            searchModel.SelectedValue="piper-lili";
            Apply();
            Require(readingList.Items.Count==0&&!archivedPlayer.HasAudio&&savedText.Text.Length==0,
                "Combining model and text filters must hide non-matches and release the selected audio.");

            var clear=Find<Button>(archivePage).Single(button=>button.Content?.ToString()=="Clear filters");
            clear.RaiseEvent(new RoutedEventArgs(System.Windows.Controls.Primitives.ButtonBase.ClickEvent));
            Require(search.Text=="cITANEHO diakritikou"&&readingList.Items.Count==1&&Equals(readingList.SelectedItem,selectedReading),
                "Clearing filters should keep the search and restore the selected reading.");
            search.Text="piper-lili";
            Require(readingList.Items.Count==1&&archivedPlayer.HasAudio&&savedText.Text=="Text was not saved with this entry.",
                "Search by model should include audio-only readings.");
            search.Text="";
            var day=speech.Load().Single(entry=>entry.Id==reading).SavedAt.LocalDateTime.Date;
            savedFrom.SelectedDate=day;
            savedTo.SelectedDate=day;
            searchModel.SelectedValue="supertonic-3";
            searchLanguage.SelectedValue="sk";
            searchVoice.SelectedValue="F1";
            Apply();
            Layout(tabs,760,560);
            Require(readingList.Items.Count==1&&Equals(readingList.SelectedItem,selectedReading),
                "Saved date, model, language and voice filters should combine with inclusive dates.");
            Save(tabs,760,560,Path.Combine(output,"read-aloud-history-filters-"+theme+".png"));
            filterSurface.Measure(new Size(400,480));
            Layout(filterSurface,400,(int)Math.Ceiling(filterSurface.DesiredSize.Height));
            Save(filterSurface,400,(int)Math.Ceiling(filterSurface.ActualHeight),Path.Combine(output,"read-aloud-filter-popup-"+theme+".png"));
            savedFrom.SelectedDate=day.AddDays(1);
            Apply();
            Require(readingList.Items.Count==1&&Equals(readingList.SelectedItem,selectedReading),
                "A reversed date range should leave the previous filters applied.");
            var voiceChip=Find<Button>(archivePage).Single(button=>System.Windows.Automation.AutomationProperties.GetName(button)=="Remove filter: Voice: F1");
            voiceChip.RaiseEvent(new RoutedEventArgs(System.Windows.Controls.Primitives.ButtonBase.ClickEvent));
            Require(readingList.Items.Count==1&&Find<Button>(archivePage).Count(button=>
                System.Windows.Automation.AutomationProperties.GetName(button).StartsWith("Remove filter:"))==3,
                "Removing one chip cleared other filters.");
            clear.RaiseEvent(new RoutedEventArgs(System.Windows.Controls.Primitives.ButtonBase.ClickEvent));
            Layout(tabs,760,560);
            Require(readingList.Items.Count==2&&Equals(readingList.SelectedItem,selectedReading),
                "Clearing Read aloud filters should restore all readings and the selected entry.");
            checks.Add("saved reading search, combined filters, audio lifetime and selection "+theme);

            var originalRow=readingList.ItemContainerGenerator.ContainerFromItem(readingList.SelectedItem) as ListBoxItem;
            Require(originalRow!=null,"History did not retain the selected reading after refresh.");
            var chooseDelete=Find<Button>(originalRow!).Single(b=>System.Windows.Automation.AutomationProperties.GetName(b).StartsWith("Delete saved reading"));
            bool allowDelete=false;
            Set(archive,"confirmDelete",(Func<ReadAloudHistoryEntry,bool>)(entry=>entry.Id==reading&&allowDelete));
            chooseDelete.RaiseEvent(new RoutedEventArgs(System.Windows.Controls.Primitives.ButtonBase.ClickEvent));
            Require(speech.Load().Count==2,"Cancelling the row action deleted a reading.");
            allowDelete=true;
            chooseDelete.RaiseEvent(new RoutedEventArgs(System.Windows.Controls.Primitives.ButtonBase.ClickEvent));
            Require(speech.Load().Single().Id==audioOnly&&!renderAction.IsEnabled&&archivedPlayer.HasAudio,
                "The delete action must remove the clicked reading and keep the audio-only entry usable.");
            checks.Add("read aloud chooses an installed alternate and deletes only the confirmed row " + theme);
            tabs.SelectedIndex=0;
            Activate(false);
            Require(!archivedPlayer.HasAudio&&savedText.Text.Length==0,"Leaving Read aloud retained decrypted audio or text.");
            checks.Add("separate Read aloud tab refreshes only explicit saves and loads original 24 kHz WAV and export "+theme);
            Layout(tabs,760,560);
            var list=Find<ListBox>(page).SingleOrDefault(x=>System.Windows.Automation.AutomationProperties.GetName(x)=="Recent dictations");
            Require(list!=null,"Main History page still opens a popup instead of containing the dictations list.");
            var transcript=Find<TextBox>(page).Single(x=>System.Windows.Automation.AutomationProperties.GetName(x)=="Selected dictation transcript");
            var player=Find<HistoryAudioPlayerControl>(page).Single();
            var playback=(HistoryAudioPlayback)typeof(HistoryAudioPlayerControl).GetField("playback",Fields)!.GetValue(player)!;
            Require(!playback.HasAudio,"Hidden History eagerly decrypted a recording.");
            Activate(true);Layout(tabs,760,560);
            Require(list!.Items.Count==20&&transcript.Text==first.OutputText&&playback.HasAudio,"Embedded History lost selection, text or original audio.");
            Require(!Find<Button>(page).Any(b=>b.Content?.ToString()=="Open transcript and audio history"),"The embedded page still has the popup launcher.");
            var playerBounds=player.TransformToAncestor(page).TransformBounds(new Rect(0,0,player.ActualWidth,player.ActualHeight));
            Require(playerBounds.Bottom<=page.ActualHeight,"Full History or a long transcript pushes playback below the wide viewport.");
            Require(player.ActualHeight<=64,"The History player still occupies two transport rows.");
            var slider=Find<Slider>(player).Single();var transport=Find<Button>(player).Where(b=>System.Windows.Automation.AutomationProperties.GetName(b) is "Play original recording" or "Pause playback" or "Stop playback and return to start").ToArray();
            Require(transport.Length==3&&transport.All(b=>b.ActualWidth==48&&b.ActualHeight==48),"The compact player shrank a transport interaction target.");
            var seekBounds=slider.TransformToAncestor(player).TransformBounds(new Rect(slider.RenderSize));
            Require(transport.All(b=>Math.Abs(b.TransformToAncestor(player).Transform(new Point(0,24)).Y-seekBounds.Top-24)<1)&&seekBounds.Width>=120,"The compact player does not keep usable seeking beside its controls.");
            Require(!Find<TextBlock>(page).Any(t=>t.Text=="History"),"History repeats its navigation label above the list.");
            Require(Find<TextBlock>(page).Any(t=>t.Text=="20 / 20"),"History lost the visible record count.");
            checks.Add("full History keeps wide playback visible "+theme);
            Save(tabs,760,560,Path.Combine(output,"layout-metrics-"+theme+".png"));
            var searchToolbar=(FrameworkElement)((DockPanel)((ScrollViewer)page.GetType().GetProperty("Content")!.GetValue(page)!).Content).Children[0];
            // Separate filters intentionally add a second row; retain useful text and visible playback.
            Require(searchToolbar.ActualHeight<=160.1,$"History search and separate filters block exceed their compact idle layout: toolbar={searchToolbar.ActualHeight}, text={transcript.ActualHeight}.");
            Require(transcript.ActualHeight>=200&&transcript.ActualHeight+searchToolbar.ActualHeight>=300,$"The selected transcript still loses height to page chrome and actions: text={transcript.ActualHeight}, player={player.ActualHeight}, page={page.ActualHeight}.");
            var open=Find<Button>(page).Single(b=>System.Windows.Automation.AutomationProperties.GetName(b)=="Open Review");
            Require(open.TransformToAncestor(page).Transform(new Point()).X>=transcript.TransformToAncestor(page).Transform(new Point()).X-24,"Review actions are still detached from their selected text.");
            Require(Find<Button>(page).Any(b=>System.Windows.Automation.AutomationProperties.GetName(b)=="More actions"),"Secondary dictation actions are not grouped in More.");
            checks.Add("detail-focused text space and actions "+theme);
            var resources=Application.Current.Resources;var oldAccent=resources["Accent"];var oldSelected=resources["Selected"];var oldInk=resources["SelectedInk"];var normalTemplate=list.ItemTemplate;
            try
            {
                resources["Accent"]=SystemColors.HighlightBrush;resources["Selected"]=SystemColors.HighlightBrush;resources["SelectedInk"]=SystemColors.HighlightTextBrush;
                // A detached tree has no Window resource invalidation broadcast;
                // construct its row template under the simulated selection palette.
                list.ItemTemplate=(DataTemplate)page.GetType().GetMethod("RowTemplate",BindingFlags.Instance|BindingFlags.NonPublic)!.Invoke(page,null)!;
                Layout(tabs,760,560);
                var container=(ListBoxItem)list.ItemContainerGenerator.ContainerFromItem(list.SelectedItem);
                Require(Find<TextBlock>(container).Where(t=>t.Text.Length>0&&t.Visibility==Visibility.Visible).All(t=>t.Foreground is SolidColorBrush brush&&brush.Color==SystemColors.HighlightTextColor),"Selected History text ignores the high-contrast selection foreground: selected="+container.IsSelected+", expected="+SystemColors.HighlightTextColor+", actual="+string.Join(";",Find<TextBlock>(container).Where(t=>t.Text.Length>0&&t.Visibility==Visibility.Visible).Select(t=>t.Text[..Math.Min(10,t.Text.Length)]+"="+t.Foreground)));
                var delete=Find<Button>(container).Single(b=>System.Windows.Automation.AutomationProperties.GetName(b).StartsWith("Delete dictation"));
                Require(delete.Foreground is SolidColorBrush deleteBrush&&deleteBrush.Color==((SolidColorBrush)resources["Ink"]).Color&&delete.Background is SolidColorBrush plateBrush&&plateBrush.Color==((SolidColorBrush)resources["Surface"]).Color,"History delete circle lost its own contrasting Surface/Ink pair.");
                checks.Add("selected History text and delete retain high contrast "+theme);
            }
            finally{resources["Accent"]=oldAccent;resources["Selected"]=oldSelected;resources["SelectedInk"]=oldInk;list.ItemTemplate=normalTemplate;Layout(tabs,760,560);}

            Save(tabs,760,560,Path.Combine(output,"integrated-history-wide-"+theme+".png"));
            checks.Add("integrated main History content "+theme);
            Layout(tabs,448,420);Save(tabs,448,420,Path.Combine(output,"integrated-history-audio-compact-"+theme+".png"));
            var compactViewport=(ScrollViewer)page.GetType().GetProperty("Content")!.GetValue(page)!;
            compactViewport.ScrollToBottom();Layout(tabs,448,420);
            var compactSlider=slider.TransformToAncestor(player).TransformBounds(new Rect(slider.RenderSize));
            Require(compactSlider.Width>=120&&player.ActualHeight<=64,"Compact History shrinks the seek target or wraps the player.");
            Save(tabs,448,420,Path.Combine(output,"integrated-history-player-compact-"+theme+".png"));
            compactViewport.ScrollToTop();Layout(tabs,760,560);
            var ui=typeof(SettingsWindow).Assembly.GetType("LocalDictation.App.Views.Ui")!;
            Button Button(string label,bool primary=false)=>(Button)ui.GetMethod("Button",BindingFlags.Static|BindingFlags.Public)!.Invoke(null,[label,(Action)(()=>{}),primary])!;
            TextBlock Text(string label)=>(TextBlock)ui.GetMethod("Text",BindingFlags.Static|BindingFlags.Public)!.Invoke(null,[label,12d,false])!;
            var nav=new ListBox();var record=Button("Record",true);var help=Button("Help");
            var connection=Text("Ready · Local transcription");var saved=Text("Saved automatically");var alert=Text("");
            using(var shell=new MainWindowShell(nav,[new Border(),new Border(),new Border(),new Border(),tabs,new Border()],record,help,connection,saved,alert))
            {
                try
                {
                    nav.SelectedIndex=(int)MainSection.History;Layout(shell,1040,760);
                    Require(shell.StatusBar.ActualHeight<=72&&shell.StatusArea.Visibility==Visibility.Collapsed,"Normal status bar did not stay compact.");
                    Require(transcript.ActualHeight>=300&&transcript.ActualHeight+searchToolbar.ActualHeight>=380,$"History content height regressed: transcript={transcript.ActualHeight}, page={page.ActualHeight}.");
                    Require(nav.Items.OfType<ListBoxItem>().Select(i=>(TextBlock)i.Content).All(t=>t.Visibility==Visibility.Visible)&&nav.ActualWidth>=144,"Named navigation was hidden or collapsed.");
                    Save(shell,1040,760,Path.Combine(output,"named-menu-shell-wide-"+theme+".png"));checks.Add("named menu and compact real main chrome "+theme);
                    Layout(shell,640,600);
                    Require(nav.Items.OfType<ListBoxItem>().Select(i=>(TextBlock)i.Content).All(t=>t.Visibility==Visibility.Visible),"Narrow window hides its menu labels.");
                    var rowDeletes=Find<Button>(list).Where(b=>System.Windows.Automation.AutomationProperties.GetName(b).StartsWith("Delete dictation")).ToArray();
                    var deleteRight=rowDeletes.Select(b=>b.TransformToAncestor(list).Transform(new Point(b.ActualWidth,0)).X).ToArray();
                    Require(deleteRight.Length>=2&&deleteRight.Max()-deleteRight.Min()<1,"History row delete targets drift horizontally with transcript length.");
                    Save(shell,640,600,Path.Combine(output,"named-menu-shell-compact-"+theme+".png"));checks.Add("named menu retained at compact width "+theme);
                    alert.Text="Windows could not restore the previous clipboard yet. Its backup is kept and restoration will retry automatically. A newer copy takes priority.";
                    connection.Text="The local transcription service is unavailable. Reconnect after checking its status.";saved.Text="Settings could not be saved. The previous valid settings are still active.";
                    Layout(shell,640,600);
                    Require(shell.StatusArea.Visibility==Visibility.Visible&&alert.ActualHeight>0&&saved.ActualHeight>0,"Compact chrome hid actionable errors.");
                    Require(!Find<Button>(shell).Any(b=>b.Content?.ToString()?.Contains("clipboard",StringComparison.OrdinalIgnoreCase)==true),"A clipboard recovery action remains in the main window.");
                    Save(shell,640,600,Path.Combine(output,"named-menu-shell-errors-"+theme+".png"));checks.Add("compact save and recovery errors remain visible "+theme);
                }
                finally{shell.PageHost.Content=null;}
            }

            var selected=list.SelectedItem;
            Property(controller,"History",store.Load());
            ((Action?)typeof(AppController).GetField("Changed",Fields)!.GetValue(controller))?.Invoke();
            Require((list.SelectedItem as DictationItem)?.Id==(selected as DictationItem)?.Id,"History refresh lost the selected dictation.");
            pending.Save(first);store.Delete(first.Id);Property(controller,"History",store.Load());
            ((Action?)typeof(AppController).GetField("Changed",Fields)!.GetValue(controller))?.Invoke();
            Require((list.SelectedItem as DictationItem) is {HasAudio:false,NeedsReview:true},"Evicted audio hid its unfinished text.");
            Require(!playback.HasAudio&&player.Visibility==Visibility.Collapsed,"Text-only recovery retained stale playback audio.");
            checks.Add("text-only recovery replaces evicted audio "+theme);
            Activate(false);Require(!playback.HasAudio&&playback.State==HistoryPlaybackState.Empty,"Leaving History retained its loaded audio.");
            Activate(true);Layout(tabs,448,420);
            var viewport=(ScrollViewer)page.GetType().GetProperty("Content")!.GetValue(page)!;
            Require(viewport.ExtentHeight>viewport.ViewportHeight,"Compact History cannot scroll to its player/actions.");
            Save(tabs,448,420,Path.Combine(output,"integrated-history-compact-"+theme+".png"));
            checks.Add("compact History scroll and selection lifetime "+theme);
            ((IDisposable)page).Dispose();
            Require(!playback.HasAudio,"Closing the main window retained History audio.");
            Activate(true);Require(!playback.HasAudio,"Disposed History reloaded protected audio.");
            checks.Add("embedded History dispose is final "+theme);
            Set(controller,"inserting",new HashSet<string>());Set(controller,"destinations",new Dictionary<string,LocalDictation.App.Services.ITextDelivery>());
            Set(controller,"canonicalReviews",new Dictionary<string,ReviewDocument>{{first.Id,first}});
            var details=new ReviewWindow(first,controller.SaveReview,controller.DismissReview,_=>Task.FromResult(new ReviewInsertionResult(false,"Synthetic")),_=>{});
            var closed=false;details.Closed+=(_,_)=>closed=true;Set(controller,"reviewWindow",details);
            try
            {
                Require(new System.Windows.Interop.WindowInteropHelper(details).Handle==0,"Deletion fixture created a native window.");
                controller.DeleteDictation(first.Id);Require(closed&&!controller.Dictations.Any(i=>i.Id==first.Id),"Deleting a dictation left its expanded editor alive.");
                checks.Add("delete closes that dictation editor "+theme);
            }
            finally{details.Close();}

        }
        finally{(page as IDisposable)?.Dispose();}
    }
    static void Layout(FrameworkElement root,int width,int height){root.Measure(new Size(width,height));root.Arrange(new Rect(0,0,width,height));root.UpdateLayout();}
    static void Save(FrameworkElement root,int width,int height,string path)
    {var bitmap=new RenderTargetBitmap(width,height,96,96,PixelFormats.Pbgra32);bitmap.Render(root);var png=new PngBitmapEncoder();png.Frames.Add(BitmapFrame.Create(bitmap));using var file=File.Create(path);png.Save(file);}
}
