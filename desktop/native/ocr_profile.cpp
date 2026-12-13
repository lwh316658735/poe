#include "ocr_profile.hpp"
#include "win_text.hpp"

#include <algorithm>

namespace poe::ocr {
namespace {

int field(const Json& data, std::string_view name, int low, int high) {
    const auto& raw = member(data, name);
    if (!raw.is_number_integer() || raw < low || raw > high) throw std::runtime_error("数字识别参数无效：" + std::string(name));
    return raw.get<int>();
}

Json rect_data(Rect bounds) {
    return {{"x", bounds.x}, {"y", bounds.y}, {"width", bounds.width}, {"height", bounds.height}};
}

Glyph read_glyph(const Json& item) {
    const int w = field(item, "width", 1, max_glyph_width), h = field(item, "height", 1, max_glyph_height);
    auto mask = text(item, "mask");
    if (mask.size() != static_cast<std::size_t>(w * h) || mask.find_first_not_of("01") != std::string::npos ||
        std::ranges::count(mask, '1') < 2) throw std::runtime_error("数字模板损坏，请重置校准");
    return {w, h, field(item, "bottom", -max_region_height, max_region_height), std::move(mask)};
}

void require_object(const Json& data) {
    if (!data.is_null() && !data.is_object()) throw std::runtime_error("数字识别配置格式无效");
}

}

Rect read_rect(const Json& data, const WindowInfo& game) {
    if (!member(data, "width").is_number_integer() || !member(data, "height").is_number_integer()) {
        throw std::runtime_error("识别区域缺少有效的宽度或高度，请按住左键重新框选");
    }
    const int width = integer(data, "width"), height = integer(data, "height");
    if (width < min_region_width || width > max_region_width || height < min_region_height || height > max_region_height) {
        throw std::runtime_error("当前框选为 " + std::to_string(width) + " × " + std::to_string(height) +
            " 像素，请按住左键重新拖动。宽度须为 " + std::to_string(min_region_width) + "–" +
            std::to_string(max_region_width) + " 像素，高度须为 " + std::to_string(min_region_height) +
            "–" + std::to_string(max_region_height) + " 像素");
    }
    const Rect rect{field(data, "x", 0, game.width), field(data, "y", 0, game.height), width, height};
    if (!rect.fits(game)) throw std::runtime_error("识别区域超出 POE 客户区，请重新框选");
    return rect;
}

Profile load_profile(const Json& data, const WindowInfo& game) {
    Profile profile;
    require_object(data);
    const auto& regions = member(data, "regions");
    const auto& glyphs = member(data, "glyphs");
    require_object(regions);
    require_object(glyphs);
    for (std::size_t i = 0; i < profile.regions.size(); ++i) {
        const auto& entry = member(regions, std::to_string(i));
        if (entry.is_null()) continue;
        Region region{read_rect(entry, game), {}};
        const auto& ink = member(entry, "ink");
        if (!ink.is_null()) {
            region.ink = Ink{static_cast<Pixel>(field(ink, "color", 0, 0xffffff)),
                field(ink, "tolerance", 1, 255), field(ink, "contrast", 1, 255)};
            const auto comma = wide(text(ink, "comma"));
            if (comma.size() == 1 && separator(comma.front())) region.ink->preferred_comma = comma.front();
        }
        profile.regions[i] = region;
    }
    for (wchar_t symbol : glyph_keys) {
        const auto key = utf8(std::wstring(1, symbol));
        const auto& glyph = member(glyphs, key);
        if (!glyph.is_null()) profile.glyphs.emplace(symbol, read_glyph(glyph));
    }
    return profile;
}

Json store_profile(Json data, const Profile& profile) {
    require_object(data);
    for (std::size_t i = 0; i < profile.regions.size(); ++i) {
        const auto& region = profile.regions[i];
        if (!region) continue;
        auto& entry = data["regions"][std::to_string(i)];
        entry.update(rect_data(region->bounds));
        if (const auto& ink = region->ink) {
            entry["ink"].update(Json{{"color", ink->color}, {"tolerance", ink->tolerance}, {"contrast", ink->contrast}});
            if (ink->preferred_comma) entry["ink"]["comma"] = utf8(std::wstring(1, ink->preferred_comma));
            else entry["ink"].erase("comma");
        } else entry.erase("ink");
    }
    auto& glyphs = data["glyphs"];
    if (glyphs.is_null()) glyphs = Json::object();
    for (wchar_t symbol : glyph_keys) {
        const auto found = profile.glyphs.find(symbol);
        const auto key = utf8(std::wstring(1, symbol));
        if (found == profile.glyphs.end()) { glyphs.erase(key); continue; }
        const auto& glyph = found->second;
        glyphs[key].update(Json{{"width", glyph.width}, {"height", glyph.height},
            {"bottom", glyph.bottom}, {"mask", glyph.mask}});
    }
    return data;
}

Json describe(const Profile& profile) {
    Json regions = Json::array();
    for (const auto& region : profile.regions) {
        if (!region) { regions.push_back(nullptr); continue; }
        auto entry = rect_data(region->bounds);
        entry["calibrated"] = region->ink.has_value();
        regions.push_back(std::move(entry));
    }
    return {{"regions", std::move(regions)}, {"missing", profile.missing()}};
}

}
