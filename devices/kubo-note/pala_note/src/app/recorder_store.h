#pragma once

#include <Arduino.h>
#include "recorder_work.h"
#include "sync_queue.h"

void startRecorderWork();
bool scanRecorderWorkSlice();
bool recorderWorkReady();
bool recorderWorkStorageUnavailable();
void retryRetainedRecorderWork();
bool reserveRecorderWork(int note, const String& utc);
bool registerRecorderWork(int note);
bool visitRecorderWork(bool newestFirst, const std::function<bool(const SyncQueueEntry&)>& visit,
                       bool includeArchived = false);
SyncQueueCounts recorderWorkCounts();
#if PALA_STAGE3
namespace archive_month { struct Month; }
bool recorderArchiveMonthReadable(archive_month::Month month);
bool discardRecorderArchiveWork(int note);
bool markRecorderProcessing(int note);
bool clearRecorderProcessing(int note);
bool recorderArchivedNoSpeech(int note);
bool recorderProcessingPending();
// -1 until the full active directory and any retained jobs establish an exact count.
int recorderAwaitingFilingCount();
int recorderUnsubmittedAudioCount();
bool recorderHasUnsubmittedAudio();
#endif
bool recorderDeliveryPlan(int note, const String& proposed, String& selected);
recorder_work::Claim claimRecorderDelivery(int note, const String& digest, const String& attemptOwner = String());
String recorderDeliveryStatus(int note, const String& attemptOwner = String());
bool finishRecorderDelivery(int note, const String& digest);
