#include "ui_locale.h"

#include <cstdio>
#include <string_view>

namespace {
using note_ui::Language;
using note_ui::TextId;
using note_ui::WeekdayWidth;
using namespace std::string_view_literals;

static_assert(note_ui::languageFromCode("sk") == Language::Slovak);
static_assert(note_ui::languageFromCode("en") == Language::English);
static_assert(!note_ui::languageFromCode("de"));
static_assert(!note_ui::languageFromCode(""));
static_assert(!note_ui::languageFromCode("en-GB"));

static_assert(note_ui::text(Language::Slovak, TextId::Recording) == "Nahrávam"sv);
static_assert(note_ui::text(Language::English, TextId::Recording) == "Recording"sv);
static_assert(note_ui::epaperText(Language::Slovak, TextId::Recording) == "NAHRAVAM"sv);
static_assert(note_ui::text(Language::Slovak, TextId::Week) == "Týždeň"sv);
static_assert(note_ui::text(Language::English, TextId::Week) == "Week"sv);
static_assert(note_ui::text(Language::Slovak, TextId::Yes) == "Áno"sv);
static_assert(note_ui::text(Language::Slovak, TextId::No) == "Nie"sv);
static_assert(note_ui::text(Language::Slovak, TextId::Cancel) == "Zrušiť"sv);
static_assert(note_ui::text(Language::English, TextId::Yes) == "Yes"sv);
static_assert(note_ui::text(Language::English, TextId::No) == "No"sv);

static_assert(note_ui::weekdayTextId(0, WeekdayWidth::Short) == TextId::MondayShort);
static_assert(note_ui::weekdayTextId(6, WeekdayWidth::Short) == TextId::SundayShort);
static_assert(note_ui::weekdayTextId(7, WeekdayWidth::Short) == TextId::Empty);
static_assert(note_ui::text(Language::Slovak, note_ui::weekdayTextId(3, WeekdayWidth::Short)) == "ŠTV"sv);
static_assert(note_ui::text(Language::English, note_ui::weekdayTextId(3, WeekdayWidth::Short)) == "THU"sv);
static_assert(note_ui::epaperText(Language::Slovak, note_ui::weekdayTextId(2, WeekdayWidth::Narrow)) == "ST"sv);
static_assert(note_ui::epaperText(Language::Slovak, note_ui::weekdayTextId(3, WeekdayWidth::Narrow)) == "TV"sv);

static_assert(note_ui::monthTextId(0) == TextId::Empty);
static_assert(note_ui::monthTextId(13) == TextId::Empty);
static_assert(note_ui::text(Language::Slovak, note_ui::monthTextId(5)) == "MÁJ"sv);
static_assert(note_ui::text(Language::English, note_ui::monthTextId(5)) == "MAY"sv);
static_assert(note_ui::text(Language::Slovak, note_ui::monthTextId(10)) == "OKT"sv);
static_assert(note_ui::text(Language::English, note_ui::monthTextId(10)) == "OCT"sv);
}  // namespace

int main() {
  std::puts("Note SK/EN locale tests passed.");
}
