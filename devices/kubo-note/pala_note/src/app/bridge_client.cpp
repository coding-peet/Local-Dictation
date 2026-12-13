#include "bridge_client.h"
#include "delivery_journal.h"
#include "wifi_trial.h"

#if PALA_BRIDGE_DISCOVERY
#include <ArduinoJson.h>
#include <ESPmDNS.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include "bridge_address.h"
#include "bridge_http_get.h"
#include "companion_host.h"
#include "network.h"
#include "rtc.h"
#include "usb_sync.h"
#include "home_bridge_status.h"
#include "settings.h"

namespace {
IPAddress cachedAddress;
uint16_t cachedPort = 0;
IPAddress cachedLocal;
IPAddress cachedGateway;
String cachedSsid;
String cachedHost;
uint32_t cachedAt = 0;
uint32_t cacheDuration = 0;
bool mdnsStarted = false;
bool httpAdvertised = false;

String selectedId;
IPAddress selectedLocal;
IPAddress selectedGateway;
String selectedSsid;
uint32_t selectedAt = 0;
WifiBacklog selectedStatus = WifiBacklog::Unavailable;
bool selectedTranscribeOnly = false;

bool onWifiLink(const IPAddress& address) {
  const IPAddress local = WiFi.localIP();
  const IPAddress mask = WiFi.subnetMask();
  return privateBridgeAddress(address[0], address[1]) &&
         mask != IPAddress() && local != address &&
         (uint32_t(address) & uint32_t(mask)) == (uint32_t(local) & uint32_t(mask));
}

bool configured(const NotePeer& peer) {
  return !peer.id.isEmpty() && !peer.host.isEmpty() && !peer.cert.isEmpty() &&
         !peer.token.isEmpty() && peer.port != 0;
}

IPAddress lookupPairedBridge(const String& host) {
  if (!host.endsWith(".local")) {
    uint8_t literal[4];
    return parseBridgeAddress(host.c_str(), literal) ? IPAddress(literal) : IPAddress();
  }
  if (!mdnsStarted) {
    char localName[19];
    snprintf(localName, sizeof(localName), "palanote-%08lx",
             static_cast<unsigned long>(ESP.getEfuseMac() & 0xffffffffULL));
    mdnsStarted = mdns_init() == ESP_OK;
    if (!mdnsStarted || mdns_hostname_set(localName) != ESP_OK) return {};
  }
  const uint32_t timeout = wifiFollowupBudget(1500);
  return mdnsStarted && timeout ? MDNS.queryHost(host.substring(0, host.length() - 6).c_str(), timeout) : IPAddress();
}

WifiBacklog probe(const NotePeer& peer, bool& transcribeOnly, bool homeOnly, bool allowIntake, int deliveryNote,
                  int pendingNote, bool& unverifiedResult) {
  if (!configured(peer) || wifiFollowupBudget(1000) < 1000) return WifiBacklog::Unavailable;
  ProviderClient client(peer);
  client.setHandshakeTimeout(2);
  String payload;
  const bool wantsDelivery = !homeOnly && deliveryNote > 0;
  const int status = pairedBridgeGet(client, "/pala/ready", {
      {"X-Pala-Clock", "1"},
      {"X-Pala-Home", homeOnly ? "1" : ""},
      {"X-Pala-Receipts", homeOnly ? "" : "1"},
      {"X-Pala-Result", !homeOnly && pendingNote > 0 ? String(pendingNote) : String()},
      {"X-Pala-Intake", !homeOnly && allowIntake ? "1" : ""},
      {"X-Pala-Delivery", wantsDelivery ? "1" : ""},
      {"X-Pala-Reasons", wantsDelivery ? "1" : ""},
      {"X-Pala-Note", wantsDelivery ? String(deliveryNote) : String()}},
      {200, 409, 502, 503}, 2000, 192, payload);
#if PALA_WIFI_TRIAL
  if (wifi_trial::trace().sampling) wifi_trial::trace().httpStatus = static_cast<uint32_t>(status);
#endif
  int receipt = 0;
  WifiBacklog readiness = WifiBacklog::Unavailable;
  if ((status == HTTP_CODE_OK || status == HTTP_CODE_SERVICE_UNAVAILABLE ||
       (homeOnly && status == HTTP_CODE_BAD_GATEWAY)) && payload.length()) {
    JsonDocument document;
    if (!deserializeJson(document, payload)) {
      const JsonVariantConst ready = document["ready"];
      readiness = homeOnly && ready.is<bool>()
          ? WifiBacklog::Ready : classifyWifiReadiness(status, ready.is<bool>(), ready.as<bool>());
      receipt = document["receipt"] | 0;
      transcribeOnly = readiness != WifiBacklog::Unavailable && document["processing"] == "transcribe";
      if (deliveryNote > 0 && transcribeOnly) readiness = WifiBacklog::Unavailable;
      if (pendingNote > 0 && readiness == WifiBacklog::Ready && document["result"] != true) {
        unverifiedResult = !deliveryNote && document["result"].isNull();
        readiness = WifiBacklog::Unavailable;
      }
      if (readiness == WifiBacklog::Ready && document["utc"].is<uint32_t>() &&
          !rtcApplyBridgeUtc(document["utc"].as<uint32_t>())) Serial.println("[RTC] Bridge time not saved");
    }
  }
#if PALA_STAGE3
  if (deliveryNote > 0 && status == HTTP_CODE_CONFLICT && payload.length()) {
    JsonDocument unavailable;
    if (!deserializeJson(unavailable, payload)) {
      const bool disabled = unavailable["reason"] == "processing_disabled" || unavailable["processing"] == "transcribe";
      delivery_journal::record(deliveryNote, "wifi", "delivery",
                               disabled ? "processing_disabled" : "destination_unavailable");
    }
  }
#endif
  if (receipt > 0 && recordingSyncAllowed()) confirmWifiTranscriptReceipt(receipt, peer.id);
  if (readiness != WifiBacklog::Unavailable) homeBridgeStatus.verified(HomeBridgeLink::Wifi);
  return readiness;
}

void remember(const String& id, WifiBacklog status) {
  selectedId = id;
  selectedStatus = status;
  selectedLocal = WiFi.localIP();
  selectedGateway = WiFi.gatewayIP();
  selectedSsid = WiFi.SSID();
  selectedAt = millis();
}
}

WifiBacklog pairedWifiBacklog(bool homeOnly, bool allowIntake, int deliveryNote, int pendingNote) {
  if (WiFi.status() != WL_CONNECTED) return WifiBacklog::Unavailable;
  const String previous = noteLastBridge();
  const int count = notePeerCount();
  int previousIndex = -1;
  for (int index = 0; index < count; ++index) {
    if (notePeerAt(index).id == previous) {
      previousIndex = index;
      break;
    }
  }
  bool transcribeOnly[kNoteMaxPeers] = {};
  int legacyResultPeer = -1;
  auto selected = selectWifiBacklog(count, previousIndex, [&](int index) {
    bool legacy = false;
    const auto status = probe(notePeerAt(index), transcribeOnly[index], homeOnly, allowIntake,
                              deliveryNote, pendingNote, legacy);
    if (legacy && legacyResultPeer < 0) legacyResultPeer = index;
    return status;
  });
  // Older Bridges can still answer a checksum-verified, status-only read.
  if (selected.index < 0 && legacyResultPeer >= 0) selected = {legacyResultPeer, WifiBacklog::Ready};
  selectedTranscribeOnly = selected.index >= 0 && transcribeOnly[selected.index];
  const String id = selected.index >= 0 ? notePeerAt(selected.index).id : String();
  remember(id, selected.status);
  if (!homeOnly && selected.status == WifiBacklog::Ready && id != previous) noteSetLastBridge(id);
  return selected.status;
}

NotePeer selectedWifiBridge() {
  if (WiFi.status() != WL_CONNECTED) return {};
  const bool sameLink = selectedLocal == WiFi.localIP() && selectedGateway == WiFi.gatewayIP() &&
                        selectedSsid == WiFi.SSID();
  const auto peer = notePeerById(selectedId);
  if (sameLink && millis() - selectedAt < 15000 &&
      (configured(peer) || selectedStatus == WifiBacklog::Unavailable)) return peer;
  if (pairedWifiBacklog() == WifiBacklog::Unavailable) return {};
  return notePeerById(selectedId);
}

bool wifiBridgeTranscriptionOnly() {
  return configured(selectedWifiBridge()) && selectedTranscribeOnly;
}

void stopNoteMdns() {
  if (mdnsStarted) MDNS.end();
  mdnsStarted = false;
  httpAdvertised = false;
}

void startCompanionMdns() {
  // Discovery and Companion share a responder on the same live interface.
  if (!mdnsStarted) mdnsStarted = mdns_init() == ESP_OK;
  const auto name = companion_host::label(palaNoteName().c_str());
  httpAdvertised = mdnsStarted && mdns_hostname_set(name.c_str()) == ESP_OK &&
                   MDNS.addService("http", "tcp", 80);
}

String companionLocalAddress() {
  char name[MDNS_NAME_BUF_LEN]{};
  if (!httpAdvertised || mdns_hostname_get(name) != ESP_OK || !name[0]) return {};
  return String(name) + ".local";
}

void resetBridgeAddressCache() {
  cacheDuration = 0;
  cachedAddress = IPAddress();
  selectedId = "";
  selectedAt = 0;
  selectedSsid = "";
  selectedTranscribeOnly = false;
  selectedStatus = WifiBacklog::Unavailable;
}

ProviderClient::ProviderClient() : peer(selectedWifiBridge()) {}

ProviderClient::ProviderClient(const NotePeer& pairedPeer) : peer(pairedPeer) {}

String ProviderClient::url(const char* path) const {
  if (!configured(peer)) return "";
  return "https://" + peer.host + ":" + String(peer.port) + path;
}

size_t ProviderClient::write(const uint8_t* data, size_t length) {
  const uint32_t remaining = wifiFollowupBudget(UINT32_MAX);
  if (remaining == UINT32_MAX) return WiFiClientSecure::write(data, length);
  if (!remaining) return 0;
  // This ESP core uses socket_timeout in its TLS write loop independently
  // of the Stream timeout applied to the underlying socket.
  const auto previous = sslclient->socket_timeout;
  sslclient->socket_timeout = std::min<uint32_t>(remaining, previous);
  const auto sent = WiFiClientSecure::write(data, length);
  sslclient->socket_timeout = previous;
  return sent;
}

int ProviderClient::connect(const char* host, uint16_t port) {
  return connect(host, port, _timeout);
}

int ProviderClient::connect(const char* host, uint16_t port, int32_t timeout) {
  if (!host || !configured(peer) || peer.host != host || port != peer.port ||
      WiFi.status() != WL_CONNECTED) return 0;

  const IPAddress local = WiFi.localIP();
  const IPAddress gateway = WiFi.gatewayIP();
  const String ssid = WiFi.SSID();
  const auto tryAddress = [&](const IPAddress& address, uint16_t destinationPort, uint32_t duration) {
    if (!onWifiLink(address)) {
#if PALA_WIFI_TRIAL
      wifi_trial::disallowed();
#endif
      return false;
    }
    // The address comes from local discovery, while TLS verifies the stored
    // hostname and certificate for this particular paired Bridge.
    const uint32_t remaining = wifiFollowupBudget(UINT32_MAX);
    if (remaining < 1000) return false;
    const auto handshake = sslclient->handshake_timeout;
    _timeout = timeout > 0 && timeout < 3500 ? timeout : 3500;
    if (remaining != UINT32_MAX) {
      _timeout = std::min<uint32_t>(_timeout, remaining / 2);
      sslclient->handshake_timeout = std::min<uint32_t>(handshake, remaining - _timeout);
    }
    const bool verified = WiFiClientSecure::connect(address, destinationPort, peer.host.c_str(),
                                                    peer.cert.c_str(), nullptr, nullptr);
    sslclient->handshake_timeout = handshake;
    _timeout = std::max<uint32_t>(1, wifiFollowupBudget(timeout > 0 ? timeout : 30000));
#if PALA_WIFI_TRIAL
    if (wifi_trial::trace().sampling) {
      auto& trace = wifi_trial::trace();
      trace.socketIp = static_cast<uint32_t>(address);
      trace.socketPort = destinationPort;
      if (verified) trace.tcpReached = 1;
      else if (trace.phase == 4) {
        // Distinguish a reachable HTTPS socket from a failure to authenticate its certificate.
        WiFiClient socket;
        trace.tcpReached = socket.connect(address, destinationPort, 1500) ? 1U : 0U;
        socket.stop();
      }
      char detail[48]{};
      wifi_trial::tls(verified, verified ? 0 : lastError(detail, sizeof(detail)));
    }
#endif
    if (!verified) return false;
    cachedLocal = local;
    cachedGateway = gateway;
    cachedSsid = ssid;
    cachedHost = peer.host;
    cachedAddress = address;
    cachedPort = destinationPort;
    cachedAt = millis();
    cacheDuration = duration;
    return true;
  };

  IPAddress tried;
  uint16_t triedPort = 0;
  if (cachedHost == peer.host && cachedLocal == local && cachedGateway == gateway &&
      cachedSsid == ssid && millis() - cachedAt < cacheDuration) {
    tried = cachedAddress;
    triedPort = cachedPort;
    const auto started = cachedAt;
    if (tryAddress(tried, triedPort, cacheDuration)) {
      cachedAt = started;
      return 1;
    }
  }

  if (!wifiFollowupBudget(1)) return 0;
  const IPAddress discovered = lookupPairedBridge(peer.host);
#if PALA_WIFI_TRIAL
  wifi_trial::resolved(static_cast<uint32_t>(discovered));
#endif
  if (discovered != IPAddress() && (discovered != tried || port != triedPort) &&
      tryAddress(discovered, port, 30000)) return 1;

  uint8_t manual[4];
  uint16_t manualPort = 0;
  if (!parseBridgeEndpoint(palaBridgeAddress().c_str(), manual, manualPort)) return 0;
  // A global fallback is unambiguous for the legacy Bridge or the only Wi-Fi peer.
  if (peer.id != "legacy") {
    for (int i = 0; i < notePeerCount(); ++i) {
      const NotePeer other = notePeerAt(i);
      if (other.id != peer.id && configured(other)) return 0;
    }
  }
  const IPAddress address(manual);
  if (!manualPort) manualPort = port;
  if ((address == discovered && manualPort == port) ||
      (address == tried && manualPort == triedPort)) return 0;
  return tryAddress(address, manualPort, 8000) ? 1 : 0;
}
#endif
