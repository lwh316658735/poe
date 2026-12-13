#pragma once

#include "digit_ocr.hpp"
#include "ocr_settings.hpp"

namespace poe::ocr {

Rect read_rect(const Json& data, const WindowInfo& game);
Profile load_profile(const Json& data, const WindowInfo& game);
Json store_profile(Json data, const Profile& profile);
Json describe(const Profile& profile);

}
