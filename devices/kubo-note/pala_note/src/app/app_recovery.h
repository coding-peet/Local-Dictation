#pragma once

#include "../../config.h"
#include "app_recovery_policy.h"

namespace app_recovery {
#if PALA_STAGE3
bool begin();
Reason lastReason();

// Call on the foreground task at a safe boundary between loop iterations
// or after transferring data. Never feed this from a timer or idle hook.
void checkpoint();

namespace detail {
class Window {
 public:
  explicit Window(bool protect);
  ~Window();
  Window(const Window&) = delete;
  Window& operator=(const Window&) = delete;

 private:
  Mode previous_;
};
}  // namespace detail

// The independent monitor may interrupt an unresponsive foreground only
// while inside an explicitly safe window. Protected scopes always win.
struct SafeWindow : private detail::Window {
  explicit SafeWindow(bool enabled = true) : Window(!enabled) {}
};
struct ProtectedWindow : private detail::Window {
  ProtectedWindow() : Window(true) {}
};
#else
inline bool begin() { return false; }
inline Reason lastReason() { return Reason::None; }
inline void checkpoint() {}
struct SafeWindow { explicit SafeWindow(bool = true) {} };
struct ProtectedWindow { ProtectedWindow() {} };
#endif
}  // namespace app_recovery
