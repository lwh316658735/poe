#pragma once

#include <charconv>
#include <string_view>

namespace poe {

inline constexpr int min_resolution_width = 800;
inline constexpr int min_resolution_height = 600;

constexpr bool supported_resolution(int width, int height) {
    return width >= min_resolution_width && height >= min_resolution_height;
}

inline bool supported_resolution(std::string_view value) {
    const auto separator = value.find('x');
    if (separator == std::string_view::npos) return false;
    const auto dimension = [](std::string_view part) {
        if (part.empty() || part.front() == '0') return 0;
        int value = 0;
        const auto end = part.data() + part.size();
        const auto [ptr, error] = std::from_chars(part.data(), end, value);
        return ptr == end && error == std::errc{} ? value : 0;
    };
    return supported_resolution(dimension(value.substr(0, separator)), dimension(value.substr(separator + 1)));
}

}
