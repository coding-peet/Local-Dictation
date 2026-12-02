#pragma once
#include "provider.h"
#include "backlog_transport.h"
#include <WiFiClientSecure.h>

#if PALA_BRIDGE_DISCOVERY
#include "note_peers.h"

class ProviderClient final : public WiFiClientSecure {
public:
  ProviderClient();
  explicit ProviderClient(const NotePeer& pairedPeer);
  using WiFiClientSecure::connect;
  size_t write(uint8_t byte) override { return write(&byte, 1); }
  size_t write(const uint8_t* data, size_t length) override;
  int connect(const char* host, uint16_t port) override;
  int connect(const char* host, uint16_t port, int32_t timeout) override;
  const NotePeer& bridge() const { return peer; }
  String url(const char* path) const;

private:
  NotePeer peer;
};

NotePeer selectedWifiBridge();
bool wifiBridgeTranscriptionOnly();
void resetBridgeAddressCache();
void startCompanionMdns();
void stopNoteMdns();
String companionLocalAddress();
WifiBacklog pairedWifiBacklog(bool homeOnly = false, bool allowIntake = false, int deliveryNote = 0, int pendingNote = 0);
#else
using ProviderClient = WiFiClientSecure;
#endif
