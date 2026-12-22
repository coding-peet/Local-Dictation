#pragma once

#include <array>
#include <cstddef>
#include <optional>
#include <string_view>

namespace note_ui {

enum class Language : std::size_t { Slovak, English };
enum class WeekdayWidth { Short, Narrow };

// Key, Slovak UTF-8, Slovak e-paper text, English.
#define NOTE_UI_STRINGS(X) \
  X(Empty, "", "", "") \
  X(LanguageMenu, "Jazyk rozhrania", "Jazyk rozhrania", "Interface language") \
  X(Slovak, "Slovenčina", "Slovencina", "Slovak") \
  X(English, "Angličtina", "Anglictina", "English") \
  X(Home, "Domov", "Domov", "Home") \
  X(Settings, "Nastavenia", "Nastavenia", "Settings") \
  X(Calendar, "Kalendár", "Kalendar", "Calendar") \
  X(SavedItems, "Uložené položky", "Ulozene polozky", "Saved items") \
  X(Archive, "Archív nahrávok", "Archiv nahravok", "Recording archive") \
  X(Battery, "Batéria", "Bateria", "Battery") \
  X(General, "Všeobecné", "Vseobecne", "General") \
  X(Delivered, "Doručené", "Dorucene", "Delivered") \
  X(HomeRefreshed, "Obnovené", "Obnovene", "Refreshed") \
  X(HomeRefreshPartial, "Čiastočne", "Ciastocne", "Partial") \
  X(HomeRefreshError, "Chyba", "Chyba", "Error") \
  X(Week, "Týždeň", "Tyzden", "Week") \
  X(WeekShort, "TÝŽ", "TYZ", "WK") \
  X(WeekNarrow, "TÝ", "TY", "WK") \
  X(DateNotSet, "Chýba dátum", "Chyba datum", "Date not set") \
  X(MondayShort, "PON", "PON", "MON") \
  X(TuesdayShort, "UTO", "UTO", "TUE") \
  X(WednesdayShort, "STR", "STR", "WED") \
  X(ThursdayShort, "ŠTV", "STV", "THU") \
  X(FridayShort, "PIA", "PIA", "FRI") \
  X(SaturdayShort, "SOB", "SOB", "SAT") \
  X(SundayShort, "NED", "NED", "SUN") \
  X(MondayNarrow, "PO", "PO", "MO") \
  X(TuesdayNarrow, "UT", "UT", "TU") \
  X(WednesdayNarrow, "ST", "ST", "WE") \
  X(ThursdayNarrow, "ŠT", "TV", "TH") \
  X(FridayNarrow, "PI", "PI", "FR") \
  X(SaturdayNarrow, "SO", "SO", "SA") \
  X(SundayNarrow, "NE", "NE", "SU") \
  X(JanuaryShort, "JAN", "JAN", "JAN") \
  X(FebruaryShort, "FEB", "FEB", "FEB") \
  X(MarchShort, "MAR", "MAR", "MAR") \
  X(AprilShort, "APR", "APR", "APR") \
  X(MayShort, "MÁJ", "MAJ", "MAY") \
  X(JuneShort, "JÚN", "JUN", "JUN") \
  X(JulyShort, "JÚL", "JUL", "JUL") \
  X(AugustShort, "AUG", "AUG", "AUG") \
  X(SeptemberShort, "SEP", "SEP", "SEP") \
  X(OctoberShort, "OKT", "OKT", "OCT") \
  X(NovemberShort, "NOV", "NOV", "NOV") \
  X(DecemberShort, "DEC", "DEC", "DEC") \
  X(Yes, "Áno", "ANO", "Yes") \
  X(No, "Nie", "NIE", "No") \
  X(Cancel, "Zrušiť", "ZRUSIT", "Cancel") \
  X(Back, "Späť", "SPAT", "Back") \
  X(Next, "Ďalej", "DALEJ", "Next") \
  X(Save, "Uložiť", "Ulozit", "Save") \
  X(Recording, "Nahrávam", "NAHRAVAM", "Recording") \
  X(LockRecording, "Zamknúť", "ZAMKNUT", "Lock") \
  X(RecordingLocked, "Zamknuté", "ZAMKNUTE", "Locked") \
  X(StopRecording, "Zastaviť", "ZASTAVIT", "Stop") \
  X(EitherButtonStops, "Zastaví hociktoré tlačidlo", "Stop: hociktore tl.", "Either button stops") \
  X(Saving, "Ukladám", "UKLADAM", "Saving") \
  X(SavingPrevious, "Ukladám predošlú", "Ukladam predoslu", "Saving last note") \
  X(Saved, "Uložené", "ULOZENE", "Saved") \
  X(Sync, "Synchronizácia", "Synchronizacia", "Sync") \
  X(Connecting, "Pripájam", "Pripajam", "Connecting") \
  X(Transcribing, "Prepisujem", "Prepisujem", "Transcribing") \
  X(Task, "Úloha", "Uloha", "Task") \
  X(Event, "Termín", "Termin", "Event") \
  X(Unavailable, "Nedostupné", "Nedostupne", "Unavailable") \
  X(Offline, "Offline", "Offline", "Offline") \
  X(RefreshFromHome, "Obnov z domovskej obrazovky", "Obnov cez Domov", "Refresh from Home") \
  X(NoUpcomingItems, "Žiadne nadchádzajúce položky", "Ziadne dalsie polozky", "No upcoming items") \
  X(NoOpenItems, "Žiadne otvorené položky", "Ziadne otvorene polozky", "No open items") \
  X(Untitled, "Bez názvu", "Bez nazvu", "Untitled") \
  X(AskKubo, "Spýtať sa Kuba", "Spytat sa Kuba", "Ask Kubo") \
  X(Listening, "Počúvam", "Pocuvam", "Listening") \
  X(Thinking, "Premýšľam", "Premyslam", "Thinking") \
  X(Searching, "Hľadám", "Hladam", "Searching") \
  X(Answer, "Odpoveď", "Odpoved", "Answer") \
  X(NoAnswer, "Bez odpovede", "Bez odpovede", "No answer") \
  X(Storage, "Úložisko", "Ulozisko", "Storage") \
  X(StorageError, "Chyba SD karty", "Chyba SD karty", "SD card error") \
  X(BluetoothPairing, "Párovanie Bluetooth", "Parovanie BT", "Bluetooth pairing") \
  X(RestartNote, "Reštartovať Note?", "Restartovat Note?", "Restart Note?") \
  X(SignIn, "Prihlásiť sa", "Prihlasit sa", "Sign in") \
  X(WaitingForTranscription, "Čaká na prepis", "Caka na prepis", "Waiting for transcription") \
  X(WaitingForDelivery, "Čaká na doručenie", "Caka na dorucenie", "Waiting for delivery") \
  X(DeleteMonth, "Odstrániť mesiac", "Odstranit mesiac", "Delete month") \
  X(StopFirstLine, "STOP ktorýmkoľvek", "STOP ktorymkolvek", "Stop with either") \
  X(StopSecondLine, "tlačidlom", "tlacidlom", "button") \
  X(Pairing, "Párovanie", "Parovanie", "Pairing") \
  X(RangeStart, "Od", "Od", "Start") \
  X(RangeEnd, "Do", "Do", "End") \
  X(WeekCompact, "T", "T", "W") \
  X(FirstItems, "Prvých", "Prvych", "First") \
  X(DeviceName, "Názov", "Nazov", "Name") \
  X(CodexHomeLimit, "Limit Codex na domovskej obrazovke", "Limit Codex na domovskej obrazovke", "Codex limit on Home") \
  X(FiveHourLimit, "5 hodín (inak týždenný limit)", "5 hodin (inak tyzdenny limit)", "5 hours (weekly fallback)") \
  X(Weekly, "Týždenný", "Tyzdenny", "Weekly") \
  X(SaveNoteSettings, "Uložiť nastavenia Note", "Ulozit nastavenia Note", "Save Note settings") \
  X(SettingsSaved, "Nastavenia Note sú uložené.", "Nastavenia Note su ulozene.", "Note settings saved.") \
  X(NoteSettings, "Nastavenia Note", "Nastavenia Note", "Note settings") \
  X(NamedSettings, "Nastavenia · {name}", "Nastavenia  {name}", "{name} settings") \
  X(NoteLocked, "Note je zamknutý", "Note je zamknuty", "Note locked") \
  X(Disconnected, "Note je odpojený", "Note je odpojeny", "Note disconnected") \
  X(Connected, "Pripojené", "Pripojene", "Connected") \
  X(ConnectedVia, "Pripojené cez {transport}", "Pripojene cez {transport}", "Connected via {transport}") \
  X(BackToNote, "Späť na {name}", "Spat na {name}", "Back to {name}") \
  X(AllowUsb, "Povoliť párovanie cez USB?", "Povolit parovanie cez USB?", "Allow USB pairing?") \
  X(Computer, "Počítač", "Pocitac", "Computer") \
  X(CheckStorageToo, "Aj s kontrolou SD?", "Aj s kontrolou SD?", "Check storage too?") \
  X(CanTakeTime, "Môže to trvať.", "Moze to trvat.", "This can take time.") \
  X(ReplyDeadline, "Na odpoveď: 30 s", "Na odpoved: 30 s", "Time to reply: 30 s") \
  X(TimeExpired, "Čas vypršal", "Cas vyprsal", "Time expired") \
  X(NoRestart, "Bez reštartu.", "Bez restartu.", "No restart.") \
  X(ReturningShortly, "Návrat o chvíľu.", "Navrat o chvilu.", "Returning shortly.") \
  X(CardInUse, "Kartu používa PC", "Kartu pouziva PC", "Card in use by PC") \
  X(RecordingPaused, "Nahrávanie pozastavené", "Nahravanie pozastavene", "Recording paused") \
  X(EjectToResume, "Pre návrat vysuň disk", "Pre navrat vysun disk", "Eject disk to resume") \
  X(StartupError, "Chyba pri štarte", "Chyba pri starte", "Startup error") \
  X(NeedsFlash, "Treba 8 MB flash", "Treba 8 MB flash", "Needs 8 MB flash") \
  X(NeedsPsram, "a 8 MB PSRAM.", "a 8 MB PSRAM.", "and 8 MB PSRAM.") \
  X(MicError, "Chyba mikrofónu", "Chyba mikrofonu", "Microphone error") \
  X(CheckSd, "Skontroluj kartu.", "Skontroluj kartu.", "Check the SD card.") \
  X(CheckMic, "Skontroluj mikrofón.", "Skontroluj mikrofon.", "Check the mic.") \
  X(RestartInstruction, "Reštartuj Note.", "Restartuj Note.", "Restart the Note.") \
  X(WhichTime, "Ktorý termín?", "Ktory termin?", "Which time?") \
  X(SaveEvent, "Uložiť termín?", "Ulozit termin?", "Save event?") \
  X(Alert, "Predstih", "Predstih", "Alert") \
  X(ReadyToPair, "Pripravené", "Pripravene", "READY TO PAIR") \
  X(Approved, "Schválené", "Schvalene", "APPROVED") \
  X(OpenSettingsPc, "Otvor nastavenia v PC", "Otvor nastavenia v PC", "Open settings on PC") \
  X(FinishOnComputer, "Dokonči v počítači", "Dokonci v pocitaci", "Finish on computer") \
  X(CompareCode, "Porovnaj kód na PC", "Porovnaj kod na PC", "Compare code on PC") \
  X(AgainBack, "Znova: späť", "Znova: spat", "AGAIN: BACK") \
  X(AllItems, "Všetko", "Vsetko", "ALL") \
  X(AlmostThere, "Takmer hotovo", "Takmer hotovo", "ALMOST THERE") \
  X(Ask, "Otázka", "Otazka", "ASK") \
  X(Companion, "Sprievodca", "Sprievodca", "COMPANION") \
  X(Done, "Hotovo", "Hotovo", "DONE") \
  X(End, "Koniec", "Koniec", "END") \
  X(Error, "Chyba", "Chyba", "ERROR") \
  X(Events, "Termíny", "Terminy", "EVENTS") \
  X(FromMemory, "Zo spomienok", "Zo spomienok", "FROM MEMORY") \
  X(HoldToExit, "Podrž obe na návrat", "Podrz obe na navrat", "Hold both to exit") \
  X(Flasher, "V Kubo Flasheri", "V Kubo Flasheri", "IN KUBO FLASHER") \
  X(Key, "Heslo", "Heslo", "Key") \
  X(LowerMinus, "Dole −", "Dole -", "LOWER -") \
  X(NoItems, "Žiadne", "Ziadne", "NO") \
  X(Note, "Poznámka", "Poznamka", "NOTE") \
  X(NotConnected, "Bez pripojenia", "Bez pripojenia", "Not connected") \
  X(OneMoment, "Moment", "Moment", "ONE MOMENT") \
  X(Organizing, "Triedim", "Triedim", "ORGANIZING") \
  X(WakeInstruction, "Stlač na prebudenie", "Stlac na prebudenie", "PRESS TO WAKE") \
  X(Ready, "Pripravené", "Pripravene", "READY") \
  X(Recalling, "Spomínam", "Spominam", "RECALLING") \
  X(Remembering, "Ukladám", "Ukladam", "REMEMBERING") \
  X(Resting, "Spánok", "Spanok", "RESTING") \
  X(SavedForLater, "Uložené na neskôr", "Ulozene na neskor", "SAVED FOR LATER") \
  X(SetupAction, "Nastaviť", "Nastavit", "SET UP") \
  X(SetupTitle, "Nastavenie", "Nastavenie", "SETUP") \
  X(Syncing, "Synchronizujem", "Synchronizujem", "SYNCING") \
  X(Tasks, "Úlohy", "Ulohy", "TASKS") \
  X(Today, "Dnes", "Dnes", "TODAY") \
  X(Updating, "Aktualizujem", "Aktualizujem", "UPDATING") \
  X(UpperPlus, "Hore +", "Hore +", "UPPER +") \
  X(Volume, "Hlasitosť", "Hlasitost", "Volume") \
  X(WithMemory, "Zo spomienok", "Zo spomienok", "WITH MEMORY") \
  X(Working, "Pracujem", "Pracujem", "WORKING") \
  X(WifiNetwork, "Sieť Wi-Fi", "Siet Wi-Fi", "Wi-Fi network") \
  X(NotReady, "Čaká na nastavenie", "Caka na nastavenie", "NOT READY YET") \
  X(HoldBoth, "Podrž obe tlačidlá", "Podrz obe tlacidla", "HOLD BOTH BUTTONS") \
  X(AuditIssues, "Počet chýb", "Pocet chyb", "Issues") \
  X(Months, "Mesiace", "Mesiace", "Months") \
  X(MonthTranscripts, "Stiahnuť prepisy za mesiac", "Stiahnut prepisy za mesiac", "Download month transcripts") \
  X(CurrentRecordings, "Aktuálne nahrávky", "Aktualne nahravky", "Current recordings") \
  X(EarlierRecordings, "Staršie nahrávky", "Starsie nahravky", "Earlier recordings") \
  X(EarlierSuffix, " (staršie nahrávky)", " (starsie nahravky)", " (earlier recordings)") \
  X(ViewLogs, "Zobraziť protokoly", "Zobrazit protokoly", "View logs") \
  X(Undated, "Čas nenastavený", "Cas nenastaveny", "Time not set") \
  X(DownloadWav, "Stiahnuť WAV", "Stiahnut WAV", "Download WAV") \
  X(Transcript, "Prepis", "Prepis", "Transcript") \
  X(ViewTranscript, "Zobraziť prepis", "Zobrazit prepis", "View transcript") \
  X(NextRecordings, "Ďalšie nahrávky", "Dalsie nahravky", "Next recordings") \
  X(InvalidMonth, "Neplatný mesiac archívu", "Neplatny mesiac archivu", "Invalid archive month") \
  X(MonthUnavailable, "Mesiac archívu je nedostupný", "Mesiac archivu je nedostupny", "Archive month unavailable") \
  X(JournalFailed, "Odstraňovanie sa zastavilo, pretože uložený záznam o jeho priebehu sa nepodarilo načítať.", "Odstranovanie sa zastavilo, pretoze ulozeny zaznam o jeho priebehu sa nepodarilo nacitat.", "Archive deletion stopped because its saved journal could not be read.") \
  X(ConfirmExpired, "Potvrdenie vypršalo alebo sa obsah mesiaca zmenil. Znova ho otvor a skontroluj počty.", "Potvrdenie vyprsalo alebo sa obsah mesiaca zmenil. Znova ho otvor a skontroluj pocty.", "The confirmation expired or the month changed. Open it again to review the counts.") \
  X(StorageBusy, "Úložisko alebo doručovanie pracuje. Skús to neskôr.", "Ulozisko alebo dorucovanie pracuje. Skus to neskor.", "Storage or delivery is busy. Try again after it reaches a safe point.") \
  X(DeletionScheduled, "Odstránenie je naplánované", "Odstranenie je naplanovane", "Archive deletion scheduled") \
  X(BackgroundDeletion, "Note spracuje tento mesiac na pozadí.", "Note spracuje tento mesiac na pozadi.", "The Note will process this month in the background.") \
  X(MonthBusy, "Tento mesiac je nedostupný, kým úložisko alebo doručovanie pracuje.", "Tento mesiac je nedostupny, kym ulozisko alebo dorucovanie pracuje.", "This month is unavailable while storage or delivery is busy.") \
  X(ConfirmDeletion, "Potvrdenie odstránenia z archívu", "Potvrdenie odstranenia z archivu", "Confirm archive deletion") \
  X(DeletePrefix, "Odstrániť ", "Odstranit ", "Delete ") \
  X(PendingAudio, "Čaká na prepis: ", "Caka na prepis: ", "Pending audio: ") \
  X(PendingDelivery, "Čaká na doručenie: ", "Caka na dorucenie: ", "Pending delivery: ") \
  X(MonthDeleteWarning, "Odstránia sa miestne súbory aj čakajúce operácie za vybraný mesiac.", "Odstrania sa miestne subory aj cakajuce operacie za vybrany mesiac.", "This removes the selected month's local files and pending work.") \
  X(GoogleUnaffected, "Položky už doručené do služieb Google tam zostanú.", "Polozky uz dorucene do sluzieb Google tam zostanu.", "Items already delivered to Google stay there.") \
  X(DeleteThisMonth, "Odstrániť tento mesiac", "Odstranit tento mesiac", "Delete this month") \
  X(AuditLoadCatalog, "Čítam katalóg", "Citam katalog", "Reading catalog") \
  X(AuditTrash, "Kontrolujem kôš", "Kontrolujem kos", "Checking trash") \
  X(AuditLoadQueue, "Čítam frontu", "Citam frontu", "Reading queue") \
  X(AuditCheckCatalog, "Kontrolujem katalóg", "Kontrolujem katalog", "Checking catalog") \
  X(AuditDiscovering, "Hľadám poznámky", "Hladam poznamky", "Finding notes") \
  X(AuditChecking, "Kontrolujem poznámky", "Kontrolujem poznamky", "Checking notes") \
  X(AuditScanOrphans, "Hľadám osirelé súbory", "Hladam osirele subory", "Checking orphans") \
  X(AuditTaskState, "Kontrolujem stav úloh", "Kontrolujem stav uloh", "Checking task state") \
  X(AuditAgendaKeys, "Kontrolujem agendu", "Kontrolujem agendu", "Checking agenda") \
  X(AuditAgendaStates, "Čítam stavy úloh", "Citam stavy uloh", "Reading task states") \
  X(AuditSortStates, "Triedim stavy úloh", "Triedim stavy uloh", "Sorting task states") \
  X(AuditSortAgenda, "Triedim agendu", "Triedim agendu", "Sorting agenda") \
  X(AuditAgendaSources, "Kontrolujem zdroje úloh", "Kontrolujem zdroje uloh", "Checking task sources") \
  X(AuditQueueSources, "Kontrolujem zdroje fronty", "Kontrolujem zdroje fronty", "Checking queue sources") \
  X(AuditBuildAgenda, "Obnovujem agendu", "Obnovujem agendu", "Rebuilding agenda") \
  X(AuditBuildQueue, "Obnovujem frontu", "Obnovujem frontu", "Rebuilding queue") \
  X(AuditVerifyAgenda, "Overujem agendu", "Overujem agendu", "Verifying agenda") \
  X(AuditVerifyQueue, "Overujem frontu", "Overujem frontu", "Verifying queue") \
  X(AuditVerifyKeys, "Overujem kľúče agendy", "Overujem kluce agendy", "Verifying agenda keys") \
  X(AuditSaving, "Ukladám výsledok", "Ukladam vysledok", "Saving result") \
  X(AuditFinished, "Kontrola skončila", "Kontrola skoncila", "Check finished") \
  X(AuditIncomplete, "Kontrola nedokončená", "Kontrola nedokoncena", "Check incomplete") \
  X(UnitRows, "riadky", "riadky", "rows") \
  X(UnitEntries, "položky", "polozky", "entries") \
  X(UnitFiles, "súbory", "subory", "files") \
  X(UnitNotes, "poznámky", "poznamky", "notes") \
  X(UnitKeys, "kľúče", "kluce", "keys") \
  X(UnitItems, "položky", "polozky", "items") \
  X(AuditStorage, "Kontrolujem úložisko", "Kontrolujem ulozisko", "Checking storage") \
  X(HomeGoogleLogin, "Prihlásiť Google", "Prihlasit Google", "Google sign-in") \
  X(HomeGoogle, "Google", "Google", "Google") \
  X(HomeWaiting, "Čaká sa", "Caka sa", "Waiting")

enum class TextId : std::size_t {
#define NOTE_UI_ID(id, sk, epaperSk, en) id,
  NOTE_UI_STRINGS(NOTE_UI_ID)
#undef NOTE_UI_ID
  Count
};

namespace detail {

struct Translation {
  const char* utf8;
  const char* epaper;
};

inline constexpr auto textCount = static_cast<std::size_t>(TextId::Count);
inline constexpr Translation translations[2][textCount] = {
#define NOTE_UI_SK(id, sk, epaperSk, en) {sk, epaperSk},
  {NOTE_UI_STRINGS(NOTE_UI_SK)},
#undef NOTE_UI_SK
#define NOTE_UI_EN(id, sk, epaperSk, en) {en, en},
  {NOTE_UI_STRINGS(NOTE_UI_EN)},
#undef NOTE_UI_EN
};

constexpr bool validLabel(std::string_view utf8, std::string_view epaper) {
  if (utf8.empty() || epaper.empty()) return false;
  for (const auto character : epaper) {
    if (static_cast<unsigned char>(character) > 127) return false;
  }
  return true;
}

#define NOTE_UI_REQUIRE_TEXT(id, sk, epaperSk, en) \
  static_assert(TextId::id == TextId::Empty || (validLabel(sk, epaperSk) && validLabel(en, en)), \
                #id " needs a translation and ASCII e-paper text.");
NOTE_UI_STRINGS(NOTE_UI_REQUIRE_TEXT)
#undef NOTE_UI_REQUIRE_TEXT
#undef NOTE_UI_STRINGS

inline constexpr std::array<TextId, 7> shortWeekdays = {
    TextId::MondayShort, TextId::TuesdayShort, TextId::WednesdayShort, TextId::ThursdayShort,
    TextId::FridayShort, TextId::SaturdayShort, TextId::SundayShort,
};
inline constexpr std::array<TextId, 7> narrowWeekdays = {
    TextId::MondayNarrow, TextId::TuesdayNarrow, TextId::WednesdayNarrow, TextId::ThursdayNarrow,
    TextId::FridayNarrow, TextId::SaturdayNarrow, TextId::SundayNarrow,
};
inline constexpr std::array<TextId, 12> months = {
    TextId::JanuaryShort, TextId::FebruaryShort, TextId::MarchShort, TextId::AprilShort,
    TextId::MayShort, TextId::JuneShort, TextId::JulyShort, TextId::AugustShort,
    TextId::SeptemberShort, TextId::OctoberShort, TextId::NovemberShort, TextId::DecemberShort,
};

}  // namespace detail

constexpr std::optional<Language> languageFromCode(std::string_view code) {
  if (code == "sk") return Language::Slovak;
  if (code == "en") return Language::English;
  return std::nullopt;
}

constexpr const char* text(Language language, TextId id) {
  return detail::translations[static_cast<std::size_t>(language)][static_cast<std::size_t>(id)].utf8;
}

constexpr const char* epaperText(Language language, TextId id) {
  return detail::translations[static_cast<std::size_t>(language)][static_cast<std::size_t>(id)].epaper;
}

// The calendar uses Monday = 0. Months use 1 through 12.
constexpr TextId weekdayTextId(std::size_t mondayBasedDay, WeekdayWidth width) {
  const auto& weekdays = width == WeekdayWidth::Narrow ? detail::narrowWeekdays : detail::shortWeekdays;
  return mondayBasedDay < weekdays.size() ? weekdays[mondayBasedDay] : TextId::Empty;
}

constexpr TextId monthTextId(std::size_t month) {
  return month > 0 && month <= detail::months.size() ? detail::months[month - 1] : TextId::Empty;
}

}  // namespace note_ui
