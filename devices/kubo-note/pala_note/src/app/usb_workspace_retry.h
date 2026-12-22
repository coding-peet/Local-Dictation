#pragma once

#include <cstdint>

// Leave one Windows watcher poll (2 s) after an interrupted manual upload.
// A status-only connection can use the remaining time but cannot renew it.
class UsbWorkspaceRetry {
 public:
  void closed(uint32_t now, bool usb, uint32_t manual, uint32_t workspace,
              uint32_t upload, bool received) {
    if (!usb || !manual || !upload || upload != workspace || !received) return;
    manual_ = manual;
    workspace_ = upload;
    started_ = now;
  }

  bool pending(uint32_t now, uint32_t manual, uint32_t workspace) {
    if (manual_ != manual || workspace_ != workspace || now - started_ >= 2400) cancel();
    return manual_ != 0;
  }

  void cancel() { manual_ = 0; }

 private:
  uint32_t manual_ = 0;
  uint32_t workspace_ = 0;
  uint32_t started_ = 0;
};
