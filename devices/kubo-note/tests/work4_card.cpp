#include "../pala_note/src/app/recorder_work.h"

#include <iostream>

// Run one recorder SD operation per process so only durable files survive a cut.
int main(int argc, char** argv) {
  if (argc < 3) return 1;
  const std::string command = argv[1], note = argv[2], claim = note + ".claim";
  if (command == "WORK-PLAN" && argc <= 4) {
    std::string selected;
    if (!recorder_work::plan(note + ".plan", claim, argc == 4 ? argv[3] : "", selected)) return 1;
    std::cout << "PLAN " << (selected.empty() ? "-" : selected);
  } else if (command == "WORK-CLAIM" && argc == 4) {
    const std::string key = argv[3];
    if (key.size() != 97 || key[64] != '.') return 1;
    switch (recorder_work::claim(claim, key.substr(0, 64), key.substr(65))) {
      case recorder_work::Claim::Granted: std::cout << "CLAIMED"; break;
      case recorder_work::Claim::Reconcile: std::cout << "RECONCILE"; break;
      case recorder_work::Claim::Conflict: std::cout << "CONFLICT"; break;
      default: return 1;
    }
  } else if (command == "WORK-DONE" && argc == 4) {
    if (!recorder_work::complete(claim, note + ".delivery", argv[3])) return 1;
    std::cout << "DELIVERED " << note;
  } else return 1;
}
