#pragma once
#include <Arduino.h>

bool handleUsbSyncLine(const String& line, bool idle);
bool recordingSyncAllowed();
bool usbSyncActive();
#if PALA_STAGE3
bool usbSyncChallengePending();
#if PALA_BRIDGE_DISCOVERY && PALA_WORKSPACE_CALENDAR
bool usbWorkspaceRetryPending();
#endif
bool recordingWorkDue(int note);
bool takeManualRecordingRetry(int note);
#endif
bool usbSyncWorking();
void cancelUsbSync();
int activeUsbOrBluetoothNote();
int preferredRecordingSyncNote();
void finishDrainedRecordingSync();
void rememberRecordingSyncNote(int note);
void finishTransportRecording(int note);
bool takeSyncHomeChanged();

using BluetoothSyncReply = void (*)(const String&);
bool handleBluetoothSyncLine(const String& line, const String& peer, BluetoothSyncReply send,
                             bool deliveryOnly, bool audioSupported);
bool readBluetoothAudio(const String& peer, uint32_t offset, uint8_t* data, size_t length);
bool bluetoothSyncActive();
bool takeBluetoothSyncDrained();
bool takeBluetoothRecorderRecheck();
bool takeBluetoothBacklogProgress(int& completed, int& total);
bool pollBluetoothOrganization();
void cancelBluetoothSync();
