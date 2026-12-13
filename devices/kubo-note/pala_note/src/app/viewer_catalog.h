#pragma once

#include "ui_locale.h"

#include <array>
#include <cstddef>
#include <string_view>

// English is also the fallback for locales without an authored translation.
// Columns: Slovak, English, German, French, Spanish, Italian, Polish, Czech,
// Russian, Ukrainian, Dutch, Portuguese.
#define VIEWER_SHARED(id) note_ui::text(note_ui::Language::Slovak, note_ui::TextId::id), \
                          note_ui::text(note_ui::Language::English, note_ui::TextId::id)
#define NOTE_VIEWER_LABELS(X) \
  X(NotTranscribedYet, "Čaká na prepis.", "Not transcribed yet.", "Noch nicht transkribiert.", "Pas encore transcrit.", "Aún no transcrito.", "Non ancora trascritto.", "Jeszcze nie przepisane.", "Zatím nepřepsáno.", "Еще не переписано.", "Ще не транскрибовано.", "Nog niet getranscribeerd.", "Ainda não transcrito.") \
  X(Indexing, "indexovanie", "indexing", "wird sortiert", "indexage", "indexación", "indicizzazione", "indeksowanie", "indexování", "индексирование", "індексація", "indexering", "indexação") \
  X(Ready, "pripravené", "ready", "bereit", "prêt", "listo", "pronto", "gotowy", "připraven", "готовый", "готовий", "klaar", "preparar") \
  X(Retry, "skúsiť znova", "retry", "erneuter Versuch", "réessayer", "rever", "riprovare", "spróbować ponownie", "opakovat", "повторить попытку", "повторити спробу", "opnieuw proberen", "tente novamente") \
  X(TranscriptionFailed, "Prepis zlyhal", "Transcription failed", "Transkription fehlgeschlagen", "Échec de la transcription", "Error de transcripción", "La trascrizione non è riuscita", "Transkrypcja nie powiodła się", "Přepis se nezdařil", "Транскрипция не удалась", "Помилка транскрипції", "Transcriptie is mislukt", "Falha na transcrição") \
  X(IndexingFailed, "Indexovanie zlyhalo", "Indexing failed", "Sortieren fehlgeschlagen", "Échec de l'indexation", "Falló la indexación", "Indicizzazione non riuscita", "Indeksowanie nie powiodło się", "Indexování se nezdařilo", "Индексирование не удалось", "Помилка індексації", "Indexeren is mislukt", "Falha na indexação") \
  X(OrganizationFailed, "Spracovanie zlyhalo", "Organization failed", "Einordnen fehlgeschlagen", "L'organisation a échoué", "La organización falló", "L'organizzazione è fallita", "Organizacja nie powiodła się", "Organizace se nezdařila", "Организация не удалась", "Організація не вдалася", "Organisatie mislukt", "Falha na organização") \
  X(Newer, "Novšie", "Newer", "Neuere", "Plus récent", "Más nuevo", "Più recente", "Nowsze", "Novější", "Новее", "Новіший", "Nieuwer", "Mais recente") \
  X(Older, "Staršie", "Older", "Ältere", "Plus vieux", "Más viejo", "Più vecchio", "Starszy", "Starší", "Старше", "Старший", "Ouder", "Mais velho") \
  X(NoMatchingMemoriesOnThisPage, "Na tejto strane sa nenašli zodpovedajúce poznámky.", "No matching memories on this page.", "Keine passenden Gedanken auf dieser Seite.") \
  X(Memory, "Spomienka ", "Memory ", "Gedanke ", "Mémoire", "Memoria", "Memoria", "Pamięć", "Paměť", "Память", "Пам'ять", "Geheugen", "Memória") \
  X(TimeNotSet, "čas nenastavený", "time not set", "Zeit nicht festgelegt", "heure non réglée", "tiempo no establecido", "orario non impostato", "czas nie jest ustawiony", "čas není nastaven", "время не установлено", "час не встановлено", "tijd niet ingesteld", "hora não definida") \
  X(Current, "teraz", "current", "aktuell") \
  X(PeakSinceRestart, "maximum od reštartu", "peak since restart", "Spitze seit Neustart") \
  X(Today, "Dnes", "Today", "Heute", "Aujourd'hui", "Hoy", "Oggi", "Dzisiaj", "Dnes", "Сегодня", "Сьогодні", "Vandaag", "Hoje") \
  X(AppointmentsTasksAndMemories, "TERMÍNY, ÚLOHY A SPOMIENKY", "APPOINTMENTS, TASKS AND MEMORIES", "TERMINE, AUFGABEN UND GEDANKEN", "RENDEZ-VOUS, TÂCHES ET SOUVENIRS", "CITAS, TAREAS Y RECUERDOS", "APPUNTAMENTI, COMPITI E RICORDI", "SPOTKANIA, ZADANIA I WSPOMNIENIA", "SCHŮZKY, ÚKOLY A VZPOMÍNKY", "ВСТРЕЧИ, ЗАДАЧИ И ВОСПОМИНАНИЯ", "ПРИЗНАЧЕННЯ, ЗАВДАННЯ ТА СПОГАДИ", "AFSPRAKEN, TAKEN EN HERINNERINGEN", "NOMEAÇÕES, TAREFAS E MEMÓRIAS") \
  X(TodayLabel, "Dnes.", "Today.", "Heute.", "Aujourd'hui.", "Hoy.", "Oggi.", "Dzisiaj.", "Dnes.", "Сегодня.", "Сьогодні.", "Vandaag.", "Hoje.") \
  X(Memories, "poznámky", "memories", "Gedanken") \
  X(InternalRam, "Interná RAM", "Internal RAM", "Interner RAM") \
  X(Complete, "Dokončiť", "Complete", "Erledigen", "Complet", "Completo", "Completare", "Kompletny", "Kompletní", "Полный", "Повний", "Compleet", "Completo") \
  X(TheAgendaIndexIsUpdating, "Aktualizujem zoznam termínov a úloh.", "The agenda index is updating.", "Index wird aktualisiert.") \
  X(TodaySSchedule, "DNEŠNÝ PROGRAM", "TODAY'S SCHEDULE", "TERMINE HEUTE", "HORAIRE DU JOUR", "HORARIO DE HOY", "IL PROGRAMMA DI OGGI", "HARMONOGRAM DZISIAJ", "DNEŠNÍ PROGRAM", "РАСПИСАНИЕ НА СЕГОДНЯ", "РОЗКЛАД НА СЬОГОДНІ", "HET SCHEMA VAN VANDAAG", "PROGRAMAÇÃO DE HOJE") \
  X(YourDayAtAGlance, "Prehľad dňa.", "Your day at a glance.", "Dein Tag auf einen Blick.", "Votre journée en un coup d'œil.", "Tu día de un vistazo.", "La tua giornata in uno sguardo.", "Twój dzień w skrócie.", "Váš den na první pohled.", "Коротко о вашем дне.", "Ваш день коротко.", "Jouw dag in één oogopslag.", "Seu dia em resumo.") \
  X(AClearDay, "Voľný deň.", "A clear day.", "Ein freier Tag.", "Une journée claire.", "Un día claro.", "Una giornata limpida.", "Pogodny dzień.", "Jasný den.", "Ясный день.", "Ясний день.", "Een heldere dag.", "Um dia claro.") \
  X(DateNotSet, "Dátum nie je nastavený.", "Date not set.", "Datum fehlt.") \
  X(NoAppointmentsAreScheduledToday, "Na dnes nemáš žiadne termíny.", "No appointments are scheduled today.", "Heute ist noch kein Termin eingetragen.", "Aucun rendez-vous n'est prévu aujourd'hui.", "No hay citas programadas para hoy.", "Nessun appuntamento è previsto per oggi.", "Na dzisiaj nie zaplanowano żadnych spotkań.", "Dnes nejsou naplánovány žádné schůzky.", "Никаких встреч на сегодня не запланировано.", "На сьогодні зустрічі не заплановано.", "Er zijn vandaag geen afspraken gepland.", "Não há compromissos agendados para hoje.") \
  X(OpenCalendar, "Otvoriť kalendár", "Open calendar", "Kalender öffnen", "Ouvrir le calendrier", "calendario abierto", "Apri il calendario", "Otwórz kalendarz", "Otevřete kalendář", "Открыть календарь", "Відкрити календар", "Agenda openen", "Abrir calendário") \
  X(OpenTasks, "OTVORENÉ ÚLOHY", "OPEN TASKS", "OFFENE AUFGABEN", "TÂCHES OUVERTES", "TAREAS ABIERTAS", "COMPITI APERTI", "ZADANIA OTWARTE", "OTEVŘENÉ ÚKOLY", "ОТКРЫТЫЕ ЗАДАЧИ", "ВІДКРИТІ ЗАВДАННЯ", "OPEN TAKEN", "TAREFAS ABERTAS") \
  X(UpNext, "Nasleduje.", "Up next.", "Als Nächstes.", "Ensuite.", "A continuación.", "Il prossimo.", "Następny.", "Další.", "Дальше.", "Далі.", "Volgende.", "A seguir.") \
  X(AllCaughtUp, "Všetko je hotové.", "All caught up.", "Alles erledigt.", "Tous rattrapés.", "Todos atrapados.", "Tutto preso.", "Wszystko złapane.", "Vše dohnáno.", "Все схвачено.", "Все наздогнали.", "Allemaal ingehaald.", "Todos apanhados.") \
  X(YouHaveNoOpenTasksRightNow, "Momentálne nemáš otvorené úlohy.", "You have no open tasks right now.", "Du hast gerade keine offene Aufgabe.", "Vous n'avez aucune tâche ouverte pour le moment.", "No tienes tareas abiertas en este momento.", "Non hai attività aperte in questo momento.", "W tej chwili nie masz żadnych otwartych zadań.", "Momentálně nemáte žádné otevřené úkoly.", "У вас сейчас нет открытых задач.", "Зараз у вас немає відкритих завдань.", "Je hebt momenteel geen openstaande taken.", "Você não tem tarefas abertas no momento.") \
  X(AllTasks, "Všetky úlohy", "All tasks", "Alle Aufgaben", "Toutes les tâches", "Todas las tareas", "Tutti i compiti", "Wszystkie zadania", "Všechny úkoly", "Все задачи", "", "Alle taken", "Todas as tarefas") \
  X(MemoriesLabel, "Spomienky", "Memories", "Gedanken", "Souvenirs", "Recuerdos", "Ricordi", "Wspomnienia", "Vzpomínky", "Воспоминания", "", "Herinneringen", "Memórias") \
  X(OpenTasksLabel, "Otvorené úlohy", "Open tasks", "Offene Aufgaben", "Tâches ouvertes", "Tareas abiertas", "Attività aperte", "Otwórz zadania", "Otevřené úkoly", "Открытые задачи", "", "Openstaande taken", "Tarefas abertas") \
  X(PendingSync, "Čaká na synchronizáciu", "Pending sync", "Wartet auf Sync") \
  X(AskYourSecondBrain, "Opýtaj sa na svoje poznámky…", "Ask your second brain…", "Frag deine Gedanken…", "Demandez à votre deuxième cerveau…", "Pregúntale a tu segundo cerebro...", "Chiedi al tuo secondo cervello...", "Zapytaj swój drugi mózg…", "Zeptejte se svého druhého mozku…", "Спросите свой второй мозг…", "Запитайте свій другий мозок...", "Vraag het aan je tweede brein...", "Pergunte ao seu segundo cérebro…") \
  X(AskName, "Otázka pre {name}", "Ask {name}", "{name} fragen", "Demandez à {name}", "Pregúntale a {name}", "Chiedi a {name}", "Zapytaj urządzenie {name}", "Zeptejte se zařízení {name}", "Спросите у устройства {name}", "Запитай у пристрою {name}", "Vraag {name}", "Pergunte a {name}") \
  X(SavedMemoriesOnName, "Spomienky uložené v zariadení {name}.", "Saved memories on {name}.", "Gespeicherte Gedanken auf {name}.", "Souvenirs enregistrés sur {name}.", "Recuerdos guardados en {name}.", "Ricordi salvati su {name}.", "Wspomnienia zapisane na urządzeniu {name}.", "Vzpomínky uložené v zařízení {name}.", "Воспоминания, сохранённые на устройстве {name}.", "Спогади, збережені на пристрої {name}.", "Opgeslagen herinneringen op {name}.", "Memórias guardadas em {name}.") \
  X(Export, "Exportovať", "Export", "Exportieren", "Exporter", "Exportar", "Esportare", "Eksport", "Vývozní", "Экспорт", "Експорт", "Exporteren", "Exportar") \
  X(Trash, "Kôš", "Trash", "Papierkorb") \
  X(NoMemoriesSavedYetHoldRecTo, "Zatiaľ tu nič nie je. Podrž REC a nahraj poznámku.", "No memories saved yet. Hold REC to capture a thought.", "Noch keine Gedanken gespeichert. Halte REC gedrückt, um etwas festzuhalten.", "Aucun souvenir enregistré pour l'instant. Maintenez REC pour capturer une pensée.", "Aún no hay recuerdos guardados. Mantenga presionado REC para capturar un pensamiento.", "Nessun ricordo ancora salvato. Tieni premuto REC per catturare un pensiero.", "Nie zapisano jeszcze żadnych wspomnień. Przytrzymaj REC, aby uchwycić myśl.", "Zatím nejsou uloženy žádné vzpomínky. Podržte REC pro zachycení myšlenky.", "Воспоминания пока не сохранены. Удерживайте REC, чтобы запечатлеть мысль.", "Ще немає спогадів. Утримуйте REC, щоб зафіксувати думку.", "Nog geen herinneringen opgeslagen. Houd REC ingedrukt om een ​​gedachte vast te leggen.", "Nenhuma memória salva ainda. Segure REC para capturar um pensamento.") \
  X(SearchMemories, "Hľadať v spomienkach…", "Search memories…", "Gedanken durchsuchen…", "Rechercher des souvenirs…", "Buscar recuerdos…", "Cerca ricordi...", "Szukaj wspomnień…", "Hledej vzpomínky…", "Поиск воспоминаний…", "Пошук спогадів…", "Zoek herinneringen…", "Pesquisar memórias…") \
  X(EmptyTranscript, "(prázdny prepis)", "(empty transcript)", "(leeres Transkript)", "(transcription vide)", "(transcripción vacía)", "(trascrizione vuota)", "(pusty zapis)", "(prázdný přepis)", "(пустой текст)", "(пуста стенограма)", "(leeg transcript)", "(transcrição vazia)") \
  X(Topics, "Témy", "Topics", "Themen", "Sujets", "Temas", "Argomenti", "Tematy", "Témata", "Темы", "Теми", "Onderwerpen", "Tópicos") \
  X(Connections, "Súvislosti", "Connections", "Verbindungen", "Relations", "Conexiones", "Connessioni", "Znajomości", "Spojení", "Соединения", "Зв'язки", "Verbindingen", "Conexões") \
  X(Actions, "Činnosti", "Actions", "Aufgaben", "Actes", "Comportamiento", "Azioni", "Działania", "Akce", "Действия", "Дії", "Acties", "Ações") \
  X(Decisions, "Rozhodnutia", "Decisions", "Entscheidungen", "Décisions", "Decisiones", "Decisioni", "Decyzje", "Rozhodnutí", "Решения", "Рішення", "Beslissingen", "Decisões") \
  X(RememberedFacts, "Zapamätané fakty", "Remembered facts", "Gemerktes", "Faits mémorisés", "Hechos recordados", "Fatti ricordati", "Zapamiętane fakty", "Zapamatovaná fakta", "Запомнившиеся факты", "Пам'ятні факти", "Herinnerde feiten", "Fatos lembrados") \
  X(OpenQuestions, "Otvorené otázky", "Open questions", "Offene Fragen", "Questions ouvertes", "Preguntas abiertas", "Domande aperte", "Otwarte pytania", "Otevřené otázky", "Открытые вопросы", "Відкриті питання", "Open vragen", "Perguntas abertas") \
  X(Moments, "Momenty", "Moments", "Momente", "Instants", "Momentos", "Momenti", "Chwile", "Okamžiky", "Моменты", "Моменти", "Momenten", "Momentos") \
  X(DownloadTxt, "Stiahnuť TXT", "Download TXT", "TXT herunterladen", "Télécharger le texte", "Descargar TXT", "Scarica TXT", "Pobierz TXT", "Stáhnout TXT", "Скачать ТХТ", "Завантажити TXT", "TXT downloaden", "Baixar TXT") \
  X(DownloadWav, VIEWER_SHARED(DownloadWav), "WAV herunterladen", "Télécharger WAV", "Descargar WAV", "Scarica WAV", "Pobierz WAV", "Stáhnout WAV", "Скачать WAV", "Завантажити WAV", "WAV downloaden", "Baixar WAV") \
  X(MoveThisMemoryToTrash, "Presunúť túto poznámku do koša?", "Move this memory to Trash?", "Diesen Gedanken in den Papierkorb verschieben?") \
  X(MoveToTrash, "Presunúť do koša", "Move to Trash", "In den Papierkorb") \
  X(Recap, "Súhrn", "Recap", "Rückblick", "Récapitulatif", "Resumen", "Riepilogo", "Podsumowanie", "Souhrn", "Сводка", "Підсумок", "Overzicht", "Resumo") \
  X(ThisMonth, "tento mesiac.", "this month.", "dieser Monat.", "ce mois-ci.", "este mes.", "questo mese.", "w tym miesiącu.", "tento měsíc.", "в этом месяце.", "цього місяця.", "deze maand.", "este mês.") \
  X(TodayRecalled, "dnešný súhrn.", "today, recalled.", "heute erinnert.", "aujourd'hui, rappelé.", "hoy, recordó.", "oggi, ha ricordato.", "dzisiaj, przypominam.", "dnes připomenuto.", "сегодня вспомнил.", "сьогодні, згадав.", "vandaag teruggeroepen.", "hoje, lembrou.") \
  X(MemoriesInThisRecap, "spomienok v súhrne", "memories in this recap", "Gedanken in diesem Rückblick", "souvenirs dans ce récapitulatif", "recuerdos en este resumen", "ricordi in questo riepilogo", "wspomnienia w tym podsumowaniu", "vzpomínky v této rekapitulaci", "воспоминания в этом резюме", "спогади в цьому підсумку", "herinneringen in dit overzicht", "memórias nesta recapitulação") \
  X(Back, VIEWER_SHARED(Back), "Zurück", "Dos", "Atrás", "Indietro", "Z powrotem", "Zadní", "Назад", "Назад", "Rug", "Voltar") \
  X(NoUnderstoodMemoriesInThisPeriodYet, "V tomto období ešte nemáš spracované spomienky.", "No understood memories in this period yet.", "In diesem Zeitraum gibt es noch keine verstandenen Gedanken.", "Aucun souvenir compris dans cette période pour l'instant.", "Aún no hay recuerdos comprendidos en este período.", "Nessun ricordo compreso in questo periodo ancora.", "Brak jeszcze zrozumiałych wspomnień z tego okresu.", "V tomto období ještě žádné pochopené vzpomínky.", "Никаких понятных воспоминаний в этот период еще нет.", "Ще немає зрозумілих спогадів у цей період.", "Nog geen begrepen herinneringen in deze periode.", "Nenhuma memória compreendida neste período ainda.") \
  X(ManageTrash, "Spravovať kôš", "Manage Trash", "Papierkorb verwalten") \
  X(KeepItemsInTrashDays, "Uchovávať položky v koši (dni)", "Keep items in Trash (days)", "Aufbewahrung (Tage)") \
  X(SaveRetention, "Uložiť dobu uchovania", "Save retention", "Aufbewahrung speichern") \
  X(MoveAllMemoriesToTrash, "Presunúť všetky poznámky do koša?", "Move all memories to Trash?", "Alle Gedanken in den Papierkorb verschieben?") \
  X(TypeMoveAllToMoveAllMemories, "Na presunutie všetkých poznámok do koša napíš MOVE ALL", "Type MOVE ALL to move all memories to Trash", "MOVE ALL eingeben, um alle Gedanken in den Papierkorb zu verschieben") \
  X(MoveAllMemoriesToTrashLabel, "Presunúť všetky poznámky do koša", "Move all memories to Trash", "Alle Gedanken verschieben") \
  X(PermanentlyEmptyTrash, "Natrvalo vyprázdniť kôš?", "Permanently empty Trash?", "Papierkorb endgültig leeren?") \
  X(TypeEmptyTrashToPermanentlyRemoveThe, "Na trvalé odstránenie položiek z koša napíš EMPTY TRASH", "Type EMPTY TRASH to permanently remove the items in Trash", "EMPTY TRASH eingeben, um den Papierkorb endgültig zu leeren") \
  X(EmptyTrash, "Vyprázdniť kôš", "Empty Trash", "Papierkorb leeren") \
  X(BackToMemories, "Späť na poznámky", "Back to memories", "Zu den Gedanken") \
  X(TrashIsEmpty, "Kôš je prázdny.", "Trash is empty.", "Der Papierkorb ist leer.") \
  X(CouldNotReadTrash, "Kôš sa nepodarilo načítať.", "Could not read Trash.", "Papierkorb konnte nicht gelesen werden.") \
  X(SearchThisPageOfTrash, "Hľadať na tejto strane koša…", "Search this page of Trash…", "Diesen Papierkorb-Abschnitt durchsuchen…") \
  X(NoTranscript, "Bez prepisu.", "No transcript.", "Kein Transkript.") \
  X(Restore, "Obnoviť", "Restore", "Wiederherstellen") \
  X(AskQuestionsAboutYourSavedMemories, "OTÁZKY K TVOJIM SPOMIENKAM", "ASK QUESTIONS ABOUT YOUR SAVED MEMORIES", "FRAGEN AN DEINE GESPEICHERTEN GEDANKEN", "POSEZ DES QUESTIONS SUR VOS SOUVENIRS SAUVEGARDÉS", "HAGA PREGUNTAS SOBRE SUS RECUERDOS GUARDADOS", "FAI DOMANDE SUI TUOI RICORDI SALVATI", "ZADAWAJ PYTANIA DOTYCZĄCE ZAPISANYCH WSPOMNIEŃ", "PTEJTE OTÁZKY TÝKAJÍCÍ SE VAŠICH ULOŽENÝCH VZPOMÍNEK", "ЗАДАВАЙТЕ ВОПРОСЫ О СОХРАНЕННЫХ ВОСПОМИНАНИЯХ", "СТАВТЕ ЗАПИТАННЯ ПРО ВАШІ ЗБЕРЕЖЕНІ СПОГАДИ", "STEL VRAGEN OVER UW OPGESLAGEN HERINNERINGEN", "FAÇA PERGUNTAS SOBRE SUAS MEMÓRIAS SALVAS") \
  X(YourQuestion, "Tvoja otázka", "Your question", "Deine Frage", "Votre question", "Tu pregunta", "La tua domanda", "Twoje pytanie", "Vaše otázka", "Ваш вопрос", "Ваше запитання", "Jouw vraag", "Sua pergunta") \
  X(NameRemembers, "{name} si pamätá", "{name} remembers", "{name} erinnert sich", "{name} se souvient", "{name} recuerda", "{name} ricorda", "{name} pamięta", "{name} vzpomíná", "{name} помнит", "{name} згадує", "{name} herinnert het zich", "{name} lembra") \
  X(MemorySources, "Zdrojové poznámky", "Memory sources", "Quellen", "Sources de mémoire", "Fuentes de memoria", "Fonti di memoria", "Źródła pamięci", "Paměťové zdroje", "Источники памяти", "Джерела пам'яті", "Geheugenbronnen", "Fontes de memória") \
  X(NameCouldNotAnswerConnectTheDevice, "{name} nemá odpoveď. Skontroluj pripojenie a spracuj aspoň jednu poznámku.", "{name} could not answer. Connect the device to Wi-Fi, add an API key, and sync at least one Smart Memory first.", "{name} konnte nicht antworten. Verbinde das Gerät mit WLAN, hinterlege einen API-Key und synchronisiere zuerst mindestens einen verstandenen Gedanken.", "{name} ne pouvait pas répondre. Connectez l'appareil au Wi-Fi, ajoutez une clé API et synchronisez d'abord au moins une mémoire intelligente.", "{name} no pudo responder. Conecte el dispositivo a Wi-Fi, agregue una clave API y sincronice primero al menos una memoria inteligente.", "{name} non poteva rispondere. Connetti il ​​dispositivo al Wi-Fi, aggiungi una chiave API e sincronizza prima almeno una Smart Memory.", "{name} nie potrafił odpowiedzieć. Podłącz urządzenie do Wi-Fi, dodaj klucz API i najpierw zsynchronizuj co najmniej jedną inteligentną pamięć.", "{name} nedokázal odpovědět. Připojte zařízení k Wi-Fi, přidejte klíč API a nejprve synchronizujte alespoň jednu inteligentní paměť.", "{name} не смогла ответить. Подключите устройство к Wi-Fi, добавьте ключ API и сначала синхронизируйте хотя бы один Smart Memory.", "{name} не міг відповісти. Підключіть пристрій до Wi-Fi, додайте ключ API та спочатку синхронізуйте принаймні одну Smart Memory.", "{name} kon geen antwoord geven. Verbind het apparaat met Wi-Fi, voeg een API-sleutel toe en synchroniseer eerst minimaal één Smart Memory.", "{name} não conseguiu responder. Conecte o dispositivo ao Wi-Fi, adicione uma chave API e sincronize pelo menos uma memória inteligente primeiro.") \
  X(Setup, "Nastavenie", "Setup", "Setup", "Installation", "Configuración", "Impostare", "Organizować coś", "Nastavení", "Настраивать", "Налаштування", "Installatie", "Configurar") \
  X(ManageWiFiLanguageAndAi, "NASTAVENIA WI-FI, JAZYKA A AI", "MANAGE WI-FI, LANGUAGE AND AI", "WLAN, SPRACHE UND KI EINSTELLEN", "GÉRER LE WI-FI, LA LANGUE ET L'IA", "GESTIONAR WI-FI, IDIOMA E IA", "GESTIRE WI-FI, LINGUA E AI", "ZARZĄDZAJ WI-FI, JĘZYKIEM I AI", "SPRAVOVAT WI-FI, JAZYK A AI", "УПРАВЛЯЙТЕ WI-FI, ЯЗЫКОМ И AI", "КЕРУВАННЯ WI-FI, МОВОЮ ТА ШІ", "BEHEER WI-FI, TAAL EN AI", "GERENCIAR WI-FI, IDIOMA E IA") \
  X(SetupLabel, "Nastavenie", "Setup", "Setup.", "Installation", "Configuración", "Impostare", "Organizować coś", "Nastavení", "Настраивать", "Налаштування", "Installatie", "Configurar") \
  X(WiFiSaved, "Wi-Fi uložená", "Wi-Fi saved", "WLAN gespeichert", "Wi-Fi enregistré", "Wi-Fi guardado", "Wi-Fi salvato", "Wi-Fi zapisane", "Wi-Fi uloženo", "Wi-Fi сохранен.", "Wi-Fi збережено", "Wifi opgeslagen", "Wi-Fi salvo") \
  X(WiFiMissing, "Chýba Wi-Fi", "Wi-Fi missing", "WLAN fehlt", "Wi-Fi manquant", "Falta wifi", "Wi-Fi mancante", "Brak Wi-Fi", "Chybí Wi-Fi", "Wi-Fi отсутствует", "Wi-Fi відсутній", "Wifi ontbreekt", "Wi-Fi ausente") \
  X(ApiKeySaved, "API kľúč uložený", "API key saved", "API-Key gespeichert", "Clé API enregistrée", "Clave API guardada", "Chiave API salvata", "Klucz API został zapisany", "Klíč API byl uložen", "Ключ API сохранен.", "Ключ API збережено", "API-sleutel opgeslagen", "Chave de API salva") \
  X(ApiKeyMissing, "Chýba API kľúč", "API key missing", "API-Key fehlt", "Clé API manquante", "Falta la clave API", "Chiave API mancante", "Brak klucza API", "Chybí klíč API", "Ключ API отсутствует", "Відсутній ключ API", "API-sleutel ontbreekt", "Chave de API ausente") \
  X(SettingsSaved, "Nastavenia uložené.", "Settings saved.", "Einstellungen gespeichert.", "Paramètres enregistrés.", "Configuración guardada.", "Impostazioni salvate.", "Ustawienia zostały zapisane.", "Nastavení uloženo.", "Настройки сохранены.", "Налаштування збережено.", "Instellingen opgeslagen.", "Configurações salvas.") \
  X(WiFiRemoved, "Wi-Fi odstránená.", "Wi-Fi removed.", "WLAN entfernt.", "Wi-Fi supprimé.", "Wi-Fi eliminado.", "Wi-Fi rimosso.", "Usunięto Wi-Fi.", "Wi-Fi odstraněno.", "Wi-Fi удален.", "Wi-Fi видалено.", "Wifi verwijderd.", "Wi-Fi removido.") \
  X(SavedNetworks, "ULOŽENÉ SIETE", "SAVED NETWORKS", "GESPEICHERTE NETZWERKE", "RÉSEAUX SAUVEGARDÉS", "REDES GUARDADAS", "RETI SALVATE", "ZAPISANE SIECI", "ULOŽENÉ SÍTĚ", "СОХРАНЕННЫЕ СЕТИ", "ЗБЕРЕЖЕНІ МЕРЕЖІ", "OPGESLAGEN NETWERKEN", "REDES SALVAS") \
  X(ConnectedAutomatically, "Automatické pripojenie.", "Connected automatically.", "Automatisch verbunden.", "Connecté automatiquement.", "Conectado automáticamente.", "Connesso automaticamente.", "Połączono automatycznie.", "Připojeno automaticky.", "Подключается автоматически.", "Підключено автоматично.", "Automatisch verbonden.", "Conectado automaticamente.") \
  X(Connected, VIEWER_SHARED(Connected), "Verbunden", "Connecté", "Conectado", "Collegato", "Połączony", "Připojeno", "Подключено", "Підключено", "Aangesloten", "Conectado") \
  X(RemoveThisWiFiFromName, "Odstrániť túto Wi-Fi zo zariadenia {name}?", "Remove this Wi-Fi from {name}?", "Dieses WLAN von {name} entfernen?", "Supprimer ce réseau Wi-Fi de {name} ?", "¿Quitar esta red Wi-Fi de {name}?", "Rimuovere questa rete Wi-Fi da {name}?", "Usunąć tę sieć Wi-Fi z urządzenia {name}?", "Odebrat tuto síť Wi-Fi ze zařízení {name}?", "Удалить эту сеть Wi-Fi с устройства {name}?", "Видалити цю мережу Wi-Fi з пристрою {name}?", "Dit wifi-netwerk verwijderen van {name}?", "Remover esta rede Wi-Fi de {name}?") \
  X(Remove, "Odstrániť", "Remove", "Entfernen", "Retirer", "Eliminar", "Rimuovere", "Usunąć", "Odstranit", "Удалять", "видалити", "Verwijderen", "Remover") \
  X(NoWiFiSavedYet, "Žiadne uložené siete.", "No Wi-Fi saved yet.", "Noch kein WLAN gespeichert.", "Aucun réseau Wi-Fi n'a encore été enregistré.", "Aún no hay Wi-Fi guardado.", "Nessuna connessione Wi-Fi ancora salvata.", "Nie zapisano jeszcze żadnej sieci Wi-Fi.", "Zatím není uložena žádná Wi-Fi.", "Wi-Fi пока не сохранен.", "Wi-Fi ще не збережено.", "Nog geen wifi opgeslagen.", "Nenhum Wi-Fi salvo ainda.") \
  X(NameAutomaticallyUsesTheStrongestAvailableNetwork, "{name} sa pripojí k najsilnejšej dostupnej sieti. Uložiť môžeš päť sietí.", "{name} automatically uses the strongest available network. Up to five networks can be stored.", "{name} nutzt automatisch das stärkste erreichbare Netzwerk. Bis zu fünf WLANs können gespeichert werden.", "{name} utilise automatiquement le réseau disponible le plus puissant. Jusqu'à cinq réseaux peuvent être stockés.", "{name} utiliza automáticamente la red más potente disponible. Se pueden almacenar hasta cinco redes.", "{name} utilizza automaticamente la rete più potente disponibile. È possibile memorizzare fino a cinque reti.", "{name} automatycznie korzysta z najsilniejszej dostępnej sieci. Można zapisać do pięciu sieci.", "{name} automaticky používá nejsilnější dostupnou síť. Lze uložit až pět sítí.", "{name} автоматически использует самую надежную доступную сеть. Можно сохранить до пяти сетей.", "{name} автоматично використовує найпотужнішу доступну мережу. Можна зберегти до п'яти мереж.", "{name} maakt automatisch gebruik van het sterkste beschikbare netwerk. Er kunnen maximaal vijf netwerken worden opgeslagen.", "{name} usa automaticamente a rede mais forte disponível. Até cinco redes podem ser armazenadas.") \
  X(Language, "JAZYK", "LANGUAGE", "SPRACHE", "LANGUE", "IDIOMA", "LINGUA", "JĘZYK", "JAZYK", "ЯЗЫК", "МОВА", "TAAL", "LINGUAGEM") \
  X(HowNameSpeaks, "Ako {name} hovorí.", "How {name} speaks.", "So spricht {name}.", "Comment {name} parle.", "Cómo habla {name}.", "Come parla {name}.", "Jak {name} mówi.", "Jak mluví {name}.", "Как говорит {name}.", "Як говорить {name}.", "Hoe {name} spreekt.", "Como {name} fala.") \
  X(InterfaceLanguage, VIEWER_SHARED(LanguageMenu), "Gerätesprache", "Langue de l'interface", "Idioma de la interfaz", "Linguaggio dell'interfaccia", "Język interfejsu", "Jazyk rozhraní", "Язык интерфейса", "Мова інтерфейсу", "Interfacetaal", "Idioma da interface") \
  X(SetsDisplayAnswersAndBriefingsYouCan, "Jazyk displeja, odpovedí a súhrnov. Diktovať môžeš v ľubovoľnom jazyku.", "Sets display, answers and briefings. You can still capture thoughts in any language.", "Gilt für Display, Antworten und Briefings. Gedanken darfst du weiterhin in jeder Sprache aufnehmen.", "Définit l’affichage, les réponses et les briefings. Vous pouvez toujours capturer des pensées dans n’importe quelle langue.", "Conjuntos de visualización, respuestas y sesiones informativas. Aún puedes capturar pensamientos en cualquier idioma.", "Imposta visualizzazione, risposte e briefing. Puoi ancora catturare pensieri in qualsiasi lingua.", "Ustawia wyświetlanie, odpowiedzi i odprawy. Nadal możesz rejestrować myśli w dowolnym języku.", "Nastavuje zobrazení, odpovědi a briefingy. Stále můžete zachytit myšlenky v jakémkoli jazyce.", "Устанавливает показ, ответы и брифинги. Вы по-прежнему можете улавливать мысли на любом языке.", "Встановлює відображення, відповіді та брифінги. Ви все ще можете записувати думки будь-якою мовою.", "Stelt weergave, antwoorden en briefings in. Je kunt nog steeds gedachten in elke taal vastleggen.", "Define exibição, respostas e briefings. Você ainda pode capturar pensamentos em qualquer idioma.") \
  X(SaveLanguage, "Uložiť jazyk", "Save language", "Sprache speichern", "Enregistrer la langue", "Guardar idioma", "Salva lingua", "Zapisz język", "Uložit jazyk", "Сохранить язык", "Зберегти мову", "Taal opslaan", "Salvar idioma") \
  X(ConnectionAi, "PRIPOJENIE A AI", "CONNECTION & AI", "VERBINDUNG & KI", "CONNEXION & IA", "CONEXIÓN E IA", "CONNESSIONE E AI", "POŁĄCZENIE I AI", "PŘIPOJENÍ A AI", "ПОДКЛЮЧЕНИЕ И ИИ", "ПІДКЛЮЧЕННЯ ТА ШІ", "VERBINDING & AI", "CONEXÃO E IA") \
  X(AddANewNetwork, "Pridať sieť.", "Add a new network.", "Neues WLAN hinzufügen.", "Ajoutez un nouveau réseau.", "Añade una nueva red.", "Aggiungi una nuova rete.", "Dodaj nową sieć.", "Přidat novou síť.", "Добавьте новую сеть.", "Додайте нову мережу.", "Voeg een nieuw netwerk toe.", "Adicione uma nova rede.") \
  X(WiFiName, "Názov Wi-Fi", "Wi-Fi name", "WLAN-Name", "Nom du Wi-Fi", "nombre wifi", "Nome Wi-Fi", "Nazwa Wi-Fi", "Název Wi-Fi", "Имя Wi-Fi", "Назва Wi-Fi", "Wi-Fi-naam", "Nome do Wi-Fi") \
  X(WiFiPassword, "Heslo Wi-Fi", "Wi-Fi password", "WLAN-Passwort", "Mot de passe Wi-Fi", "contraseña wifi", "Password Wi-Fi", "Hasło Wi-Fi", "Heslo Wi-Fi", "Пароль Wi-Fi", "Пароль Wi-Fi", "Wi-Fi-wachtwoord", "Senha Wi-Fi") \
  X(LeaveEmptyToKeepTheExistingPassword, "Prázdne pole ponechá doterajšie heslo", "Leave empty to keep the existing password", "Leer lassen, um das vorhandene zu behalten", "Laisser vide pour conserver le mot de passe existant", "Déjelo vacío para mantener la contraseña existente", "Lascia vuoto per mantenere la password esistente", "Pozostaw puste, aby zachować istniejące hasło", "Chcete-li zachovat stávající heslo, ponechte prázdné", "Оставьте пустым, чтобы сохранить существующий пароль.", "Залиште порожнім, щоб зберегти існуючий пароль", "Laat dit leeg om het bestaande wachtwoord te behouden", "Deixe em branco para manter a senha existente") \
  X(SavedEnterOnlyToReplace, "Uložené — vyplň iba pri zmene", "Saved — enter only to replace", "Gespeichert — nur zum Ersetzen eingeben", "Enregistré : saisissez uniquement pour remplacer", "Guardado: ingrese solo para reemplazar", "Salvato: inserisci solo per sostituire", "Zapisano — wprowadź tylko w celu zastąpienia", "Uloženo – zadejte pouze pro nahrazení", "Сохранено — вводите только для замены", "Збережено — введіть лише для заміни", "Opgeslagen — voer alleen in om te vervangen", "Salvo — insira apenas para substituir") \
  X(Voice, "Hlas", "Voice", "Stimme", "Voix", "Voz", "Voce", "Głos", "Hlas", "Голос", "Голос", "Stem", "Voz") \
  X(Male, "Mužský", "Male", "Männlich", "Mâle", "Masculino", "Maschio", "Mężczyzna", "Samec", "Мужской", "Чоловік", "Mannelijk", "Macho") \
  X(Female, "Ženský", "Female", "Weiblich", "Femelle", "Femenino", "Femmina", "Kobieta", "Žena", "Женский", "Жінка", "Vrouwelijk", "Fêmea") \
  X(TheApiKeyStaysInPrivateDevice, "API kľúč ostáva v zariadení a na tejto stránke sa nezobrazuje.", "The API key stays in private device storage and is never shown on this page.", "Der API-Key bleibt im privaten Gerätespeicher und wird auf dieser Seite nie angezeigt.", "La clé API reste dans le stockage privé de l'appareil et n'est jamais affichée sur cette page.", "La clave API permanece en el almacenamiento privado del dispositivo y nunca se muestra en esta página.", "La chiave API rimane nell'archivio del dispositivo privato e non viene mai mostrata in questa pagina.", "Klucz API pozostaje w prywatnej pamięci urządzenia i nigdy nie jest pokazywany na tej stronie.", "Klíč API zůstává v soukromém úložišti zařízení a na této stránce se nikdy nezobrazuje.", "Ключ API остается в хранилище частного устройства и никогда не отображается на этой странице.", "Ключ API залишається в приватному сховищі пристрою та ніколи не відображається на цій сторінці.", "De API-sleutel blijft in de privéopslag van het apparaat en wordt nooit op deze pagina weergegeven.", "A chave API permanece no armazenamento privado do dispositivo e nunca é mostrada nesta página.") \
  X(SaveConnection, "Uložiť pripojenie", "Save connection", "Verbindung speichern", "Enregistrer la connexion", "Guardar conexión", "Salva connessione", "Zapisz połączenie", "Uložit připojení", "Сохранить соединение", "Зберегти з'єднання", "Verbinding opslaan", "Salvar conexão") \
  X(RemoveTheApiKeyFromThisDevice, "Odstrániť API kľúč zo zariadenia?", "Remove the API key from this device?", "API-Key vom Gerät entfernen?", "Supprimer la clé API de cet appareil ?", "¿Eliminar la clave API de este dispositivo?", "Rimuovere la chiave API da questo dispositivo?", "Usunąć klucz API z tego urządzenia?", "Odebrat klíč API z tohoto zařízení?", "Удалить ключ API с этого устройства?", "Видалити ключ API з цього пристрою?", "De API-sleutel van dit apparaat verwijderen?", "Remover a chave de API deste dispositivo?") \
  X(RemoveApiKey, "Odstrániť API kľúč", "Remove API key", "API-Key entfernen", "Supprimer la clé API", "Eliminar clave API", "Rimuovi la chiave API", "Usuń klucz API", "Odebrat klíč API", "Удалить ключ API", "Видалити ключ API", "API-sleutel verwijderen", "Remover chave de API") \
  X(OpenTrash, "Otvoriť kôš", "Open Trash", "Papierkorb öffnen") \
  X(MissingNum, "Chýba číslo poznámky.", "Missing num", "Missing num") \
  X(InvalidNum, "Neplatné číslo poznámky.", "Invalid num", "Invalid num") \
  X(FileNotFound, "Súbor sa nenašiel.", "File not found", "File not found") \
  X(RecordingRecoveryPending, "Nahrávka čaká na obnovenie.", "Recording recovery pending", "Recording recovery pending") \
  X(InvalidRecording, "Neplatná nahrávka.", "Invalid recording", "Invalid recording") \
  X(InvalidMemoryNumber, "Neplatné číslo poznámky.", "Invalid memory number", "Invalid memory number") \
  X(TheMemoryCouldNotBeMovedTo, "Poznámku sa nepodarilo presunúť do koša. Skontroluj SD kartu.", "The memory could not be moved to Trash. Check the SD card.", "The memory could not be moved to Trash. Check the SD card.") \
  X(ConfirmationDidNotMatchEnterMoveAll, "Potvrdenie sa nezhoduje. Zadaj MOVE ALL.", "Confirmation did not match. Enter MOVE ALL.", "Confirmation did not match. Enter MOVE ALL.") \
  X(CouldNotMoveEveryMemoryReviewTrash, "Niektoré poznámky sa nepodarilo presunúť. Pred ďalším pokusom skontroluj kôš.", "Could not move every memory. Review Trash before retrying.", "Could not move every memory. Review Trash before retrying.") \
  X(InvalidMemoryNumberLabel, "Neplatné číslo poznámky.", "Invalid memory number.", "Invalid memory number.") \
  X(CouldNotRestoreThisMemoryCheckThe, "Poznámku sa nepodarilo obnoviť. Skontroluj SD kartu.", "Could not restore this memory. Check the SD card.", "Could not restore this memory. Check the SD card.") \
  X(EnterARetentionBetween1And3650, "Zadaj dobu uchovania od 1 do 3650 dní.", "Enter a retention between 1 and 3650 days.", "Enter a retention between 1 and 3650 days.") \
  X(CouldNotSaveTrashRetention, "Dobu uchovania v koši sa nepodarilo uložiť.", "Could not save Trash retention.", "Could not save Trash retention.") \
  X(ConfirmationDidNotMatchEnterEmptyTrash, "Potvrdenie sa nezhoduje. Zadaj EMPTY TRASH.", "Confirmation did not match. Enter EMPTY TRASH.", "Confirmation did not match. Enter EMPTY TRASH.") \
  X(TrashCouldNotBeFullyEmptiedCheck, "Kôš sa nepodarilo úplne vyprázdniť. Skontroluj SD kartu.", "Trash could not be fully emptied. Check the SD card.", "Trash could not be fully emptied. Check the SD card.") \
  X(InvalidQuestion, "Neplatná otázka.", "Invalid question", "Invalid question") \
  X(InvalidLanguage, "Neplatný jazyk.", "Invalid language", "Invalid language") \
  X(MissingBridgeAddress, "Chýba adresa Bridge.", "Missing Bridge address", "Missing Bridge address") \
  X(EnterAPrivateIpv4AddressWithAn, "Zadaj súkromnú adresu IPv4, prípadne aj port, alebo nechaj pole prázdne.", "Enter a private IPv4 address with an optional port, or leave the field empty.", "Enter a private IPv4 address with an optional port, or leave the field empty.") \
  X(CouldNotSaveTheBridgeAddress, "Adresu Bridge sa nepodarilo uložiť.", "Could not save the Bridge address.", "Could not save the Bridge address.") \
  X(InvalidSettings, "Neplatné nastavenia.", "Invalid settings", "Invalid settings") \
  X(UnknownWiFi, "Neznáma sieť Wi-Fi.", "Unknown Wi-Fi", "Unknown Wi-Fi") \
  X(CouldNotClearTheApiKeyPlease, "Kľúč API sa nepodarilo odstrániť. Skús to znova.", "Could not clear the API key. Please try again.", "Could not clear the API key. Please try again.") \
  X(NotFound, "Stránka sa nenašla.", "Not found", "Not found") \
  X(UpdatingTheIndexThisPageWillReload, "Aktualizujem zoznam. Stránka sa znova načíta.", "Updating the index. This page will reload.", "Index wird aktualisiert. Diese Seite wird erneut geladen.") \
  X(FirstPage, "Prvá strana", "First page", "Erste Seite") \
  X(NextPage, "Ďalšia strana", "Next page", "Weiter") \
  X(Due, "Termín ", "Due ", "Fällig ", "Exigible", "Pendiente", "Dovuto", "Należny", "Splatné", "Должный", "належний", "Vanwege", "Devido") \
  X(MemoryLabel, "Spomienka č. ", "Memory #", "Gedanke #", "Mémoire #", "Memoria #", "Memoria n.", "Pamięć #", "paměť č.", "Номер памяти", "№ пам'яті", "Geheugen #", "Memória #") \
  X(Done, "Hotovo", "Done", "Erledigt", "Fait", "Hecho", "Fatto", "Zrobione", "Hotovo", "Сделанный", "Готово", "Klaar", "Feito") \
  X(Open, "Otvorené", "Open", "Offen", "Ouvrir", "Abierto", "Aprire", "Otwarte", "OTEVŘENO", "Открыть", "ВІДЧИНЕНО", "Open", "Abrir") \
  X(Event, "Udalosť", "Event", "Termin", "Événement", "Evento", "Evento", "Wydarzenie", "Událost", "Событие", "Подія", "Evenement", "Evento") \
  X(Task, VIEWER_SHARED(Task), "Aufgabe", "Tâche", "Tarea", "Compito", "Zadanie", "Úkol", "Задача", "завдання", "Taak", "Tarefa") \
  X(Tasks, "Úlohy", "Tasks", "Aufgaben") \
  X(OpenLabel, "otvorené", "open", "offen", "ouvrir", "abierto", "aprire", "Otwarte", "OTEVŘENO", "открыть", "ВІДЧИНЕНО", "open", "abrir") \
  X(Total, "celkom", "total", "gesamt", "total", "total", "totale", "całkowity", "celkový", "общий", "всього", "totaal", "total") \
  X(ContinueToTheNextPageForMore, "Ďalšie položky sú na nasledujúcej strane.", "Continue to the next page for more entries.", "Weitere Einträge auf der nächsten Seite.") \
  X(NoFurtherTasks, "Žiadne ďalšie úlohy.", "No further tasks.", "Keine weiteren Aufgaben.") \
  X(NoTasksRememberedYet, "Zatiaľ nemáš žiadne úlohy.", "No tasks remembered yet.", "Noch keine Aufgaben gespeichert.", "Aucune tâche mémorisée pour l'instant.", "Aún no se recuerdan tareas.", "Nessuna attività ancora ricordata.", "Nie zapamiętano jeszcze żadnych zadań.", "Zatím si nepamatujete žádné úkoly.", "Задачи пока не сохранены.", "Завдання ще не запам’яталися.", "Er zijn nog geen taken onthouden.", "Nenhuma tarefa lembrada ainda.") \
  X(Calendar, VIEWER_SHARED(Calendar), "Kalender") \
  X(ThisMonthLabel, "Tento mesiac", "This month", "Heute") \
  X(NoAppointmentsOrDatedTasksInThis, "V tomto mesiaci nemáš termíny ani úlohy s dátumom.", "No appointments or dated tasks in this month.", "Keine Termine in diesem Monat.") \
  X(InvalidTaskStatus, "Neplatný stav úlohy.", "Invalid task status", "Invalid task status") \
  X(StorageIsUpdatingPleaseRetryTheEdit, "Úložisko sa aktualizuje. Skús úpravu zopakovať.", "Storage is updating. Please retry the edit.", "Storage is updating. Please retry the edit.") \
  X(InvalidTask, "Neplatná úloha.", "Invalid task", "Invalid task") \
  X(TaskNotFound, "Úloha sa nenašla.", "Task not found", "Task not found") \
  X(CouldNotSaveTheTaskOnThe, "Úlohu sa nepodarilo uložiť na SD kartu. Skús úpravu zopakovať.", "Could not save the task on the SD card. Please retry the edit.", "Could not save the task on the SD card. Please retry the edit.") \
  X(RetryLabel, "Opakovaný pokus", "Retry", "Versuch") \
  X(OpenaiApiKey, "Kľúč API OpenAI", "OpenAI API Key", "OpenAI API-Key") \
  X(Queued, "Čaká vo fronte", "Queued", "Warteschlange") \
  X(ProcessingFailed, "Spracovanie zlyhalo", "Processing failed", "Verarbeitung fehlgeschlagen") \
  X(Decision, "Rozhodnutie", "Decision", "Entscheidung") \
  X(PreviousMonth, "Predchádzajúci mesiac", "Previous month", "Voriger Monat", "Mois précédent", "Mes anterior", "Mese precedente", "Poprzedni miesiąc", "Předchozí měsíc", "Предыдущий месяц", "Попередній місяць", "Vorige maand", "Mês anterior") \
  X(NextMonth, "Ďalší mesiac", "Next month", "Nächster Monat", "Mois prochain", "Mes próximo", "Il mese prossimo", "Przyszły miesiąc", "Příští měsíc", "В следующем месяце", "Наступного місяця", "Volgende maand", "Próximo mês") \
  X(Agenda, "Program", "Agenda", "Agenda", "Ordre du jour", "Orden del día", "ordine del giorno", "Porządek obrad", "Agenda", "Повестка дня", "Порядок денний", "Agenda", "Agenda") \
  X(Mon, "Po", "Mon", "Mo") \
  X(Tue, "Ut", "Tue", "Di") \
  X(Wed, "St", "Wed", "Mi") \
  X(Thu, "Št", "Thu", "Do") \
  X(Fri, "Pi", "Fri", "Fr") \
  X(Sat, "So", "Sat", "Sa") \
  X(Sun, "Ne", "Sun", "So") \
  X(NoteSignIn, "Prihlásenie do Note", "Note sign in", "Note sign in") \
  X(SignInToNote, "Prihlásiť sa do Note", "Sign in to Note", "Sign in to Note") \
  X(NotePassword, "Heslo pre Note", "Note password", "Note password") \
  X(ShowPassword, "Zobraziť heslo", "Show password", "Show password") \
  X(HidePassword, "Skryť heslo", "Hide password", "Hide password") \
  X(SignIn, VIEWER_SHARED(SignIn), "Sign in") \
  X(SigningIn, "Prihlasujem…", "Signing in…", "Anmeldung läuft…") \
  X(SetTheNotePasswordInNoteSettings, "Nastav heslo v nastaveniach Note cez spárované pripojenie USB.", "Set the Note password in Note settings over a paired USB connection.", "Set the Note password in Note settings over a paired USB connection.") \
  X(QueueOrganizing, "Triedim", "organizing", "organizing") \
  X(QueueTranscribing, "Prepisujem", "transcribing", "transcribing") \
  X(QueueLocal, "Spracované cez USB", "usb-local", "usb-local") \
  X(QueueStorageError, "Chyba úložiska", "storage-error", "storage-error") \
  X(UnknownState, "Neznámy stav", "Unknown status", "Unknown status") \
  X(Inbox, "Doručené", "Inbox", "Inbox") \
  X(OpenNoteAddress, "Otvor adresu zobrazenú na Note.", "Open the address shown on the Note.", "Open the address shown on the Note.") \
  X(OpenCompanionDirect, "Ak chceš zmeniť nastavenia alebo poznámky, otvor Web Companion priamo.", "Open Web Companion directly to change settings or memories.", "Open Web Companion directly to change settings or memories.") \
  X(NoteExport, "Export poznámok", "Note export", "Notizen exportieren") \
  X(Filter, "Filter", "Filter", "Filter") \
  X(AllTags, "Všetky", "All", "Alle")

enum class ViewerId : std::size_t {
#define VIEWER_ID(name, ...) name,
  NOTE_VIEWER_LABELS(VIEWER_ID)
#undef VIEWER_ID
  Count
};

namespace note_viewer {
inline constexpr std::array<std::string_view, 12> codes = {
    "sk", "en", "de", "fr", "es", "it", "pl", "cs", "ru", "uk", "nl", "pt"};
inline constexpr std::array<const char*, 12> locales = {
    "sk-SK", "en-GB", "de-DE", "fr-FR", "es-ES", "it-IT", "pl-PL", "cs-CZ",
    "ru-RU", "uk-UA", "nl-NL", "pt-PT"};

constexpr std::size_t languageIndex(std::string_view code) {
  for (std::size_t i = 0; i < codes.size(); ++i)
    if (codes[i] == code) return i;
  return 1;
}

inline constexpr auto labels = [] {
  constexpr const char* source[][codes.size()] = {
#define VIEWER_ROW(name, ...) {__VA_ARGS__},
    NOTE_VIEWER_LABELS(VIEWER_ROW)
#undef VIEWER_ROW
  };
  std::array<std::array<const char*, static_cast<std::size_t>(ViewerId::Count)>, codes.size()> table{};
  for (std::size_t language = 0; language < codes.size(); ++language)
    for (std::size_t id = 0; id < table[language].size(); ++id)
      table[language][id] = source[id][language] ? source[id][language] : source[id][1];
  return table;
}();
}  // namespace note_viewer
#undef NOTE_VIEWER_LABELS
#undef VIEWER_SHARED
