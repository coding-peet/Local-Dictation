#pragma once

#include <cstdint>

bool startBluetoothSync();
bool startBluetoothHomeDelivery();
bool bluetoothHomeDeliveryOpen();
bool bluetoothEnrollmentAvailable();
#if PALA_STAGE3
void noteBluetoothArchiveActivity();
void noteBluetoothSettingsActivity(uint32_t idleMs);
bool bluetoothArchiveWindowActive();
#endif
bool startBluetoothEnrollment();
bool bluetoothEnrollmentOpen();
bool bluetoothEnrollmentPrompt(uint32_t& code);
void bluetoothEnrollmentConfirm(bool accept);
bool pollBluetoothSync();
void stopBluetoothSync();
// Call on the loop task after stopping the active window and before starting Wi-Fi.
bool releaseBluetoothForWifi();
