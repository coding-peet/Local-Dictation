#pragma once

#if PALA_WORKSPACE_CALENDAR
#include <stddef.h>
#include <stdint.h>

class String;
constexpr size_t kWorkspaceCalendarMaxBytes = PALA_STAGE3 ? 32768 : 16384;
enum class WorkspaceCalendarWrite { Rejected, Offline, Online, Unsupported, Pending };

void loadWorkspaceCalendar();
void requestWorkspaceCalendarRefresh();
void requestManualWorkspaceRefresh();
bool manualWorkspaceRefreshFailed();
bool workspaceCalendarFresh();
uint32_t workspaceCalendarRefreshRequest();
bool workspaceCalendarRefreshPending();
void markWorkspaceCalendarOffline();
WorkspaceCalendarWrite refreshWorkspaceCalendar();
WorkspaceCalendarWrite storePairedWorkspaceCalendar(const String& body, const String& peer, uint32_t request);
int workspaceCalendarPages();
void showWorkspaceCalendar(int page);
#if PALA_STAGE3
int workspaceSavedItemsPages();
void showWorkspaceSavedItems(int page);
#endif
#endif
