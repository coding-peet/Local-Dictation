# Recorder Calendar date confirmation

Use the existing two-date Note screen when an overnight relative date needs
the user's decision. Reuse the recorder's durable V2 plan and claim receipts.

1. Reproduce the swallowed overnight date choice in Bridge unit tests.
2. Return two concrete plans with a typed date-choice reason on paired Wi-Fi.
   USB and BLE send each bounded candidate separately in the current paired
   recorder session. Older firmware keeps the recording pending.
3. Display both dates through the existing calendar UI. Persist only the
   explicitly selected plan before obtaining a delivery claim. Timeout,
   interruption and disconnect keep the original recording pending.
4. Verify both choices, retry without model regeneration, transport failure,
   and the existing recorder/native regressions. Build the ESP32 candidate.

No calendar write occurs until a concrete date has been selected. A retry
uses the same selected plan and existing idempotent delivery receipt.
