#pragma once

enum class HomeRefreshResult { Full, Partial, Error, WorkspaceOffline };

struct ManualHomeFeedback {
  HomeRefreshResult result;
  char localTime[6];
};
