#pragma once

#include "bridge_client.h"
#include <initializer_list>

#if PALA_BRIDGE_DISCOVERY
struct BridgeGetHeader {
  const char* name;
  String value;
};

int pairedBridgeGet(ProviderClient& client, const char* path, std::initializer_list<BridgeGetHeader> headers,
                    std::initializer_list<int> bodyStatuses, uint16_t readTimeoutMs, size_t bodyLimit, String& payload);
#endif
