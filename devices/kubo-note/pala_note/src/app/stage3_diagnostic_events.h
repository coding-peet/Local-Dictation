#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <string_view>

namespace stage3_diagnostics {

struct Event {
  uint32_t at;
  const char* name;
  uint32_t detail;
};

template<std::size_t Capacity>
class Trace {
  static_assert(Capacity > 0);

 public:
  void push(uint32_t at, const char* name, uint32_t detail) {
    events_[next_] = {at, name, detail};
    next_ = (next_ + 1) % Capacity;
    if (count_ < Capacity) ++count_;
  }

  void clear() { next_ = count_ = 0; }

  template<class Visitor>
  void visit(Visitor visitEvent) const {
    const std::size_t first = (next_ + Capacity - count_) % Capacity;
    for (std::size_t i = 0; i < count_; ++i) visitEvent(events_[(first + i) % Capacity]);
  }

 private:
  std::array<Event, Capacity> events_{};
  std::size_t next_ = 0;
  std::size_t count_ = 0;
};

// Values are virtual input levels: upper=1, lower=2. Schedule each duration
// from when the last level was applied, so a slow UI cannot compress taps.
class ButtonPlayback {
 public:
  // This action starts a separate release timer, not a button level.
  static constexpr int testClip = 4;
  static constexpr int testLong = 5;

  bool start(std::string_view name, uint32_t now) {
    if (active()) return false;
    if (name == "triple") {
      steps_ = triple;
      size_ = std::size(triple);
    } else if (name == "test-clip") {
      steps_ = fixture;
      size_ = std::size(fixture);
    } else if (name == "test-long") {
      steps_ = longFixture;
      size_ = std::size(longFixture);
    } else if (name == "recover") {
      steps_ = recover;
      size_ = std::size(recover);
    } else if (name == "companion") {
      steps_ = companion;
      size_ = std::size(companion);
    } else if (name == "upper" || name == "lower") {
      steps_ = name == "upper" ? upper : lower;
      size_ = std::size(upper);
    } else {
      return false;
    }
    index_ = 0;
    due_ = now + 200;
    return true;
  }

  bool active() const { return index_ < size_; }
  void cancel() { index_ = size_; }

  int next(uint32_t now, bool inCompanion) {
    if (!active() || static_cast<int32_t>(now - due_) < 0) return -1;
    const Step step = steps_[index_++];
    if (step.requiresCompanion && !inCompanion) {
      cancel();
      return -1;
    }
    due_ = now + step.durationMs;
    return step.level;
  }

 private:
  struct Step {
    int level;
    uint32_t durationMs;
    bool requiresCompanion;
  };
  static constexpr Step fixture[] = {{testClip, 0, false}};
  static constexpr Step longFixture[] = {{testLong, 0, false}};
  static constexpr Step upper[] = {{1, 70, false}, {0, 0, false}};
  static constexpr Step lower[] = {{2, 70, false}, {0, 0, false}};
  static constexpr Step triple[] = {{1, 70, false}, {0, 85, false}, {1, 70, false}, {0, 85, false}, {1, 70, false}, {0, 0, false}};
  static constexpr Step recover[] = {{3, 16000, false}, {0, 0, false}};
  static constexpr Step companion[] = {{3, 3600, false}, {0, 40000, false}, {3, 3600, true}, {0, 0, false}};
  const Step* steps_ = nullptr;
  std::size_t index_ = 0;
  std::size_t size_ = 0;
  uint32_t due_ = 0;
};

// Run independently of the foreground Ask Kubo call. REC is timed from the
// audio worker's first output, so a slow network cannot move it before speech.
class AskRecPlayback {
 public:
  explicit AskRecPlayback(uint32_t now) : due_(now + 200) {}
  bool active() const { return step_ != Step::Done; }

  int next(uint32_t now, bool speechStarted) {
    if (step_ == Step::WaitForSpeech && speechStarted) {
      step_ = Step::RecDown;
      due_ = now + 500;
    }
    if (static_cast<int32_t>(now - due_) < 0) return -1;
    switch (step_) {
      case Step::QuestionDown:
        step_ = Step::QuestionUp;
        due_ = now + 1000;
        return 2;
      case Step::QuestionUp:
        step_ = Step::WaitForSpeech;
        due_ = now + 120000;
        return 0;
      case Step::RecDown:
        step_ = Step::RecUp;
        due_ = now + 2000;
        return 1;
      case Step::RecUp:
        step_ = Step::Done;
        return 0;
      case Step::WaitForSpeech:
        step_ = Step::Done;
        return -1;
      case Step::Done:
        return -1;
    }
    return -1;
  }

 private:
  enum class Step { QuestionDown, QuestionUp, WaitForSpeech, RecDown, RecUp, Done };
  Step step_ = Step::QuestionDown;
  uint32_t due_;
};

}  // namespace stage3_diagnostics
