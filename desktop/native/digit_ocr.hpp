#pragma once

#include "platform.hpp"

#include <array>
#include <map>
#include <span>

namespace poe::ocr {

inline constexpr std::wstring_view glyph_keys = L"0123456789，,";
// 两种逗号可以各有模板，进度和匹配歧义只计算一个分隔符类别。
inline constexpr auto alphabet = glyph_keys.substr(0, glyph_keys.size() - 1);
inline constexpr bool separator(wchar_t ch) { return ch == L',' || ch == L'，'; }
inline constexpr int min_region_width = 3, min_region_height = 6;
inline constexpr int max_region_width = 512, max_region_height = 128;
inline constexpr int max_glyph_width = 64, max_glyph_height = 96;
inline constexpr int vertical_margin = 6;
inline constexpr std::size_t sample_count = 3;

struct Rect {
    int x, y, width, height;
    bool fits(const WindowInfo& game) const;
    Rect capture_area(const WindowInfo& game) const;
};

using Pixel = std::uint32_t; // 32-bit top-down BGRX, high byte ignored.
struct Image {
    int width, height;
    std::vector<Pixel> pixels;
    int above = 0, below = 0;
};

struct Ink {
    Pixel color;
    int tolerance, contrast;
    wchar_t preferred_comma = 0;
};

struct Glyph {
    int width, height, bottom;
    std::string mask;
};

struct Region {
    Rect bounds;
    std::optional<Ink> ink;
};

struct Profile {
    std::array<std::optional<Region>, 2> regions;
    std::map<wchar_t, Glyph> glyphs;
    std::string missing() const;
};

struct Reading {
    std::string status;
    std::string raw;
    std::optional<int> value;
    std::optional<double> score;
    std::optional<int> maximum = {};
};

struct Amount {
    int current;
    std::optional<int> maximum;
};

std::optional<int> parse_integer(std::string_view label);
std::optional<Amount> parse_amount(std::string_view label);
Profile calibrate(Profile profile, std::size_t index, std::string_view label, std::span<const Image> samples);
Reading recognize(const Profile& profile, std::size_t index, const Image& image);

}
