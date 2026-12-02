#pragma once
#include <Arduino.h>

#include "home_dashboard.h"
#include "home_refresh_result.h"

HomeDeliveryCounts homeDeliveryCounts();
void restoreHomeDeliveryRefresh();
void invalidateRecorderHomeDelivery();
void homeDeliveryRefreshAttempted(uint32_t now);
bool storeHomeDelivery(const String& payload, bool& changed);
bool storeManualHomeDelivery(const String& payload, bool& changed);
bool homeDeliveryNeedsRefresh(uint32_t now);
bool homeDeliveryNeedsFollowup(uint32_t now);
bool homeDeliveryNeedsBluetoothFollowup(uint32_t now);
void homeDeliveryBluetoothAttempted(uint32_t now);
bool homeDeliveryKeepingBluetoothAwake(uint32_t now);
void refreshHomeDeliveryAfterSubmission();
bool refreshHomeDelivery(bool manual = false, HomeRefreshResult* result = nullptr);
void startManualHomeRefresh();
uint32_t manualHomeRefreshRequest();
bool completeManualHomeRefresh(uint32_t request, HomeRefreshResult result = HomeRefreshResult::Error);
void manualHomeDeliveryCommitted();
const ManualHomeFeedback* manualHomeFeedbackForRow(int waiting);
bool manualHomeFeedbackNeedsRedraw();
