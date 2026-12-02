#include "bridge_http_get.h"
#if PALA_BRIDGE_DISCOVERY
#include <HTTPClient.h>
#include "http_response.h"
#include "network.h"

static bool readBridgeStatus(int status, std::initializer_list<int> bodyStatuses) {
  return std::find(bodyStatuses.begin(), bodyStatuses.end(), status) != bodyStatuses.end();
}

static int passiveBridgeGet(ProviderClient& client, const char* path, std::initializer_list<BridgeGetHeader> headers,
                            std::initializer_list<int> bodyStatuses, uint16_t readTimeoutMs, size_t bodyLimit,
                            String& payload) {
  constexpr uint32_t connectMs = 1500;
  if (recordingRequestedDuringSync() || wifiFollowupBudget(connectMs) < connectMs) return -1;
  const auto& peer = client.bridge();
  if (!client.connect(peer.host.c_str(), peer.port, connectMs)) return -1;
  if (recordingRequestedDuringSync() || !wifiFollowupBudget(1)) return -1;
  client.setTimeout(wifiFollowupBudget(connectMs));
  String request = String("GET ") + path + " HTTP/1.1\r\nHost: " + peer.host + ":" +
                   std::to_string(peer.port).c_str() + "\r\nAuthorization: Bearer " + peer.token + "\r\n";
  for (const auto& header : headers) {
    if (header.value.length()) request += String(header.name) + ": " + header.value + "\r\n";
  }
  request += "Connection: close\r\nAccept-Encoding: identity\r\n\r\n";
  if (client.write(reinterpret_cast<const uint8_t*>(request.c_str()), request.length()) != request.length()) return -1;

  // A byte-at-a-time peer must not extend the passive deadline for headers or body.
  PalaHttpResponse reply(bodyLimit);
  const uint32_t started = millis();
  const uint32_t readMs = wifiFollowupBudget(readTimeoutMs);
  while (millis() - started < readMs && wifiFollowupBudget(1) && !recordingRequestedDuringSync()) {
    if (client.available()) {
      const int byte = client.read();
      if (byte >= 0) reply.feed(static_cast<char>(byte));
    } else if (!client.connected()) {
      reply.eof();
    } else {
      delay(1);
      continue;
    }
    if (reply.status >= 200 && !readBridgeStatus(reply.status, bodyStatuses)) return reply.status;
    if (reply.failed()) return -1;
    if (reply.done()) {
      payload = reply.body.c_str();
      return reply.status;
    }
  }
  return -1;
}

int pairedBridgeGet(ProviderClient& client, const char* path, std::initializer_list<BridgeGetHeader> headers,
                    std::initializer_list<int> bodyStatuses, uint16_t readTimeoutMs, size_t bodyLimit, String& payload) {
  payload = "";
  if (wifiFollowupBudget(UINT32_MAX) != UINT32_MAX) {
    const int status = passiveBridgeGet(client, path, headers, bodyStatuses, readTimeoutMs, bodyLimit, payload);
    client.stop();
    return status;
  }
  HTTPClient http;
  const String url = client.url(path);
  if (!url.length() || !http.begin(client, url)) return -1;
  http.setConnectTimeout(1500);
  http.setTimeout(readTimeoutMs);
  http.addHeader("Authorization", "Bearer " + client.bridge().token);
  for (const auto& header : headers) {
    if (header.value.length()) http.addHeader(header.name, header.value);
  }
  const int status = http.GET();
  const int length = http.getSize();
  if (readBridgeStatus(status, bodyStatuses) && length > 0 && static_cast<size_t>(length) <= bodyLimit) {
    payload = http.getString();
    if (payload.length() != static_cast<size_t>(length)) payload = "";
  }
  http.end();
  return status;
}
#endif
