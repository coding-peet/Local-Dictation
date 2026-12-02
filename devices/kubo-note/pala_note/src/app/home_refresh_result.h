#pragma once

enum class HomeRefreshResult { Full, Partial, Error };

struct ManualHomeFeedback {
  HomeRefreshResult result;
  char localTime[6];
};
