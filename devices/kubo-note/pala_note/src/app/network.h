#pragma once
#include <Arduino.h>

struct PalaPerformanceStats {
  uint32_t transcriptionMs = 0;
  uint32_t embeddingMs = 0;
  uint32_t answerMs = 0;
  uint32_t speechMs = 0;
};

PalaPerformanceStats palaPerformanceStats();
void palaSetBackgroundNetworkMode(bool active);
bool palaBackgroundNetworkMode();
void setWifiFollowupDeadline(uint32_t startedAt, uint32_t budgetMs);
uint32_t wifiFollowupBudget(uint32_t requestedMs);

bool transcribe(const String& wavPath, int noteNum);
bool transcribeQuestion(const String& wavPath, String& question);
#if PALA_STAGE3
bool requestKuboAnswer(const String& question, String& answer);
#endif
bool understandNote(int noteNum);
using OrganizationPost = bool (*)(const char*, const String&, String&, uint16_t, String*, const String&);
String recordingBridge(int note, const String& candidate);
void confirmWifiTranscriptReceipt(int note, const String& peer);
bool understandNoteOverBluetooth(int noteNum, OrganizationPost post, bool (*serviceConnection)(), const String& peer);
bool answerFromBrain(const String& question, String& answer, std::vector<int>& sourceNotes);
bool answerAgendaQuestion(const String& question, String& answer, std::vector<int>& sourceNotes);
bool buildDailyBriefing(String& answer, int& taskCount, int& eventCount);
bool buildWeeklyBriefing(String& answer, int& taskCount, int& eventCount);
bool synthesizeBrainSpeech(const String& text, const char* outputPath, bool fast = true);
bool playBrainSpeech(const String& text, const char* fallbackPath, int sourceCount,
                     bool fast = true, uint32_t* interruptedRecEdge = nullptr);
// No transcript was committed. Bridge has durable audio for every part.
constexpr int kWifiProcessingHandoff = -1;
int processPendingNotes(int preferredNote = -1, int maxNotes = 1, bool exactNoteOnly = false, bool retryNow = false);
bool recordingRequestedDuringSync();

void setupTransferServer();
void maintainCompanionAgenda();
void stopWifi();
void stopTransferMode();
