#pragma once

#include <windows.h>

#include <algorithm>

namespace poe {

inline constexpr SIZE trade_price_loading_size{340, 132};
inline constexpr SIZE trade_price_draft_size{580, 218};
inline constexpr LONG trade_price_compact_width = 384;
inline constexpr LONG trade_price_results_width = 900;
inline constexpr LONG trade_price_results_side_width = 720;
inline constexpr LONG trade_price_minimum_side_width = 348;

inline RECT trade_price_bounds(RECT work, POINT cursor, SIZE preferred, UINT dpi,
    LONG minimum_side_width = trade_price_minimum_side_width) {
    const auto shorter_edge = std::min(work.right - work.left, work.bottom - work.top);
    if (shorter_edge <= 0) return {};
    const auto scale = [dpi](LONG size) -> LONG { return MulDiv(size, dpi ? dpi : USER_DEFAULT_SCREEN_DPI, USER_DEFAULT_SCREEN_DPI); };
    const auto margin = std::min(scale(10), shorter_edge / 8);
    const auto gap = std::min(scale(20), shorter_edge / 8);
    work = {work.left + margin, work.top + margin, work.right - margin, work.bottom - margin};
    cursor.x = std::clamp(cursor.x, work.left, work.right);
    cursor.y = std::clamp(cursor.y, work.top, work.bottom);

    const auto height = std::min(scale(preferred.cy), work.bottom - work.top);
    auto width = std::min(scale(preferred.cx), work.right - work.left);
    const auto left = cursor.x - gap - work.left;
    const auto right = work.right - cursor.x - gap;
    if (std::max(left, right) >= std::min(width, scale(minimum_side_width))) {
        const bool place_right = right >= left;
        width = std::min(width, place_right ? right : left);
        const auto x = place_right ? cursor.x + gap : cursor.x - gap - width;
        const auto y = std::clamp(cursor.y - height / 2, work.top, work.bottom - height);
        return {x, y, x + width, y + height};
    }

    const auto above = cursor.y - gap - work.top;
    const auto below = work.bottom - cursor.y - gap;
    const bool place_below = below >= above;
    const auto x = std::clamp(cursor.x - width / 2, work.left, work.right - width);
    const auto y = std::clamp(place_below ? cursor.y + gap : cursor.y - gap - height, work.top, work.bottom - height);
    return {x, y, x + width, y + height};
}

inline RECT trade_preview_bounds(RECT work, RECT popup, LONG anchor_y, SIZE preferred, UINT dpi) {
    const auto scale = [dpi](LONG size) { return MulDiv(size, dpi ? dpi : USER_DEFAULT_SCREEN_DPI, USER_DEFAULT_SCREEN_DPI); };
    const auto margin = scale(8);
    const auto gap = scale(8);
    work = {work.left + margin, work.top + margin, work.right - margin, work.bottom - margin};
    const auto width = std::min<LONG>(work.right - work.left, scale(preferred.cx));
    const auto height = std::min<LONG>(work.bottom - work.top, scale(preferred.cy));
    const auto minimum_width = scale(200);
    if (width < minimum_width || height <= 0) return {};

    const auto left = popup.left - gap - work.left;
    const auto right = work.right - popup.right - gap;
    const auto above = popup.top - gap - work.top;
    const auto below = work.bottom - popup.bottom - gap;
    const auto side_space = std::max(left, right);
    const auto vertical_space = std::max(above, below);
    const bool fits_vertically = vertical_space >= std::min<LONG>(scale(120), height);
    if (side_space >= width || (side_space >= minimum_width && !fits_vertically)) {
        const bool to_right = right >= width || right >= left;
        const auto actual_width = std::min(width, to_right ? right : left);
        const auto x = to_right ? popup.right + gap : popup.left - gap - actual_width;
        const auto y = std::clamp(anchor_y - height / 2, work.top, work.bottom - height);
        return {x, y, x + actual_width, y + height};
    }
    if (!fits_vertically) return {};
    const auto actual_height = std::min(height, vertical_space);
    const auto x = std::clamp(popup.right - width, work.left, work.right - width);
    const auto y = below >= above ? popup.bottom + gap : popup.top - gap - actual_height;
    return {x, y, x + width, y + actual_height};
}

}
