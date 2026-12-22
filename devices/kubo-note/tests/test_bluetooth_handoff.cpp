#include <cassert>
#include <cstdint>

#include "../pala_note/src/app/bluetooth_handoff.h"

using pala_ble::RadioHandoff;

// The application can stop its BLE window before Bluedroid finishes
// stopping advertisements or disconnecting a peer.
int main() {
  // Starting Bluedroid with a fragmented internal heap can block Arduino's
  // GATT registration. A healthy warm controller can be reused directly.
  assert(pala_ble::canStartController(162 * 1024, 20 * 1024));
  assert(!pala_ble::canStartController(83 * 1024, 20 * 1024));
  assert(!pala_ble::canStartController(162 * 1024, 7 * 1024));

  RadioHandoff radio;
  assert(radio.quiet());
  assert(radio.start());
  assert(!radio.quiet());
  assert(!radio.start());
  assert(radio.requestStop());
  assert(!radio.quiet());
  assert(!radio.start());
  radio.stopComplete(false);
  assert(!radio.quiet());
  assert(radio.requestStop());
  radio.stopComplete(true);
  assert(radio.quiet());

  // A physical connection can beat a queued stop. A rejected second
  // peer also has to finish disconnecting, even with no active session.
  assert(radio.start());
  assert(radio.requestStop());
  radio.connected();
  radio.stopComplete(true);
  assert(!radio.quiet());
  radio.connected();
  radio.disconnected(1);
  assert(!radio.quiet());
  assert(!radio.start());
  radio.disconnected(0);
  assert(radio.quiet());

  // Failed advertising startup leaves no pending radio work.
  assert(radio.start());
  radio.startFailed();
  assert(radio.quiet());

  // Wait for the controller with a bounded deadline across millis wrap.
  uint32_t ms = UINT32_MAX - 22;
  assert(radio.start());
  assert(radio.requestStop());
  assert(!radio.waitForIdle([&] { return ms; }, [&] { ms += 5; }));
  assert(ms < 1000 && !radio.quiet());
  assert(radio.waitForIdle([&] { return ms; }, [&] { radio.stopComplete(true); }));
  for (int i = 0; i < 1000; ++i) {
    assert(radio.start());
    radio.connected();
    assert(!radio.quiet());
    radio.disconnected(0);
    assert(radio.quiet());
  }
}
