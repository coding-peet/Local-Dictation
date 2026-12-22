#pragma once

#include "delivery_journal_store.h"

namespace delivery_journal {

// Best effort. Recording and delivery never depend on diagnostic storage.
void record(int note, std::string_view transport, std::string_view stage, std::string_view reason);
Read read(uint32_t before, Entry& entry);
bool needsAccount(int waiting);

}  // namespace delivery_journal
