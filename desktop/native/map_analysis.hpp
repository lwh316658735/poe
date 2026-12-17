#pragma once

#include "workflow.hpp"

namespace poe {

inline constexpr char map_analysis_hotkey_setting[] = "map_analysis_hotkey";
inline constexpr char default_map_analysis_hotkey[] = "ctrl+f";

// 返回空值时，调用方应跳过该物品。
Json analyze_map_item(std::string_view clipboard);

}
