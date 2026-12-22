#include "ask_transfer.h"
#include "http_response.h"
#include "record_priority.h"
#include <cassert>
#include <string>

int main() {
  // A cold ASR start can take tens of seconds, but a stalling partial reply
  // or trickling socket must never keep the foreground indefinitely.
  constexpr uint32_t start = UINT32_MAX - 1000;
  static_assert(ask_transfer::waiting(start, start, start + 45000U, false));
  static_assert(!ask_transfer::waiting(start, start, start + 110000U, false));
  static_assert(ask_transfer::waiting(start, start + 10000U, start + 17999U, true));
  static_assert(!ask_transfer::waiting(start, start + 10000U, start + 18000U, true));
  static_assert(!ask_transfer::waiting(start, start + 109999U, start + 110000U, true));

  // HTTP 200 must not turn a truncated transcription or web result into speech.
  for (const std::string payload : {R"({"text":"What is a river?"})",
                                    R"({"status":"public","answer":"A watercourse."})"}) {
    const std::string wire = "HTTP/1.1 200 OK\r\nContent-Length: " +
                             std::to_string(payload.size()) + "\r\n\r\n" + payload;
    for (size_t size = 0; size <= wire.size(); ++size) {
      PalaHttpResponse reply;
      for (size_t i = 0; i < size; ++i) reply.feed(wire[i]);
      reply.eof();
      if (size == wire.size()) {
        assert(reply.done() && !reply.failed() && reply.body == payload);
      } else {
        assert(!reply.done() && reply.failed());
      }
    }
  }

  // A held REC press can arrive at any byte. Closing an Ask window preserves
  // the capture even when the button was released before the socket returned.
  rec_priority::Gate microphone;
  microphone.arm();
  assert(microphone.request());
  microphone.disarm();
  assert(microphone.pending() && microphone.takeRequest());
  microphone.complete();
  assert(microphone.pending() && !microphone.claimForeground());
  microphone.release();
  assert(!microphone.pending());
}
