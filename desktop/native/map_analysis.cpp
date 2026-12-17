#include "map_analysis.hpp"
#include "items.hpp"

#include <algorithm>
#include <array>

namespace poe {
namespace {

constexpr std::array bonus_fields{"rarity", "currency", "threads", "maps"};
using Bonuses = std::array<std::optional<int>, bonus_fields.size()>;

struct MapAffix {
    std::string_view name;
    Bonuses bonuses;
};

// PoEDB 简体中文词缀表，2026-12-17。
// https://poedb.tw/cn/Maps_uber_tier · CC BY-NC-SA 3.0
// 来自 ModsView 的 normal 词缀中可在 uber_tier_map 生成的前后缀。
// 数值顺序为物品稀有度、通货、丝线（PoEDB 亦译丝缕）、地图。
constexpr std::array catalog{
    MapAffix{"连锁的", {56, {}, {}, {}}},
    MapAffix{"暴击之", {8, {}, {}, 35}},
    MapAffix{"狂怒之", {8, {}, {}, 35}},
    MapAffix{"耐力之", {8, {}, {}, 35}},
    MapAffix{"曝露之", {11, {}, {}, {}}},
    MapAffix{"放大的", {56, {}, {}, {}}},
    MapAffix{"夺命之", {56, {}, {}, {}}},
    MapAffix{"猛毒之", {49, {}, {}, {}}},
    MapAffix{"残暴的", {56, {}, {}, {}}},
    MapAffix{"缓冲的", {8, {}, {}, 35}},
    MapAffix{"奴役的", {56, {}, {}, {}}},
    MapAffix{"压制的", {8, {}, {}, 35}},
    MapAffix{"坚信的", {8, 47, {}, {}}},
    MapAffix{"凝血之", {25, {}, {}, {}}},
    MapAffix{"惩罚的", {8, 47, {}, {}}},
    MapAffix{"诅咒之", {11, {}, 35, {}}},
    MapAffix{"无力之", {35, {}, {}, {}}},
    MapAffix{"坚韧之", {28, {}, {}, {}}},
    MapAffix{"丰饶的", {8, 47, {}, {}}},
    MapAffix{"反抗者的", {8, {}, {}, {}}},
    MapAffix{"支配之", {8, {}, {}, 35}},
    MapAffix{"紧绷的", {8, {}, {}, 40}},
    MapAffix{"无常的", {11, {}, 53, {}}},
    MapAffix{"虹光的", {36, {}, {}, {}}},
    MapAffix{"渎神的", {36, {}, {}, {}}},
    MapAffix{"飘忽的", {28, {}, {}, {}}},
    MapAffix{"终极的", {8, 47, {}, {}}},
    MapAffix{"勇士之", {8, 47, {}, {}}},
    MapAffix{"吸流之", {8, 45, {}, {}}},
    MapAffix{"困境之", {8, {}, 35, {}}},
    MapAffix{"饥饿的", {8, {}, {}, {}}},
    MapAffix{"庇护的", {8, {}, {}, 35}},
    MapAffix{"异样的", {8, {}, 60, {}}},
    MapAffix{"转瞬之", {6, {}, 35, {}}},
    MapAffix{"穿透之", {36, {}, {}, {}}},
    MapAffix{"腐朽之", {11, {}, {}, {}}},
    MapAffix{"瓦尔多的", {11, {}, {}, {}}},
    MapAffix{"合成的", {8, {}, {}, {}}},
    MapAffix{"抗争之", {12, 64, {}, {}}},
    MapAffix{"焚灭的", {8, {}, {}, {}}},
    MapAffix{"收藏之", {8, {}, {}, {}}},
    MapAffix{"裂片之", {8, {}, {}, {}}},
    MapAffix{"背叛之", {27, {}, {}, {}}},
    MapAffix{"持续之", {8, {}, {}, {}}},
    MapAffix{"迷宫的", {27, {}, {}, {}}},
    MapAffix{"稀释的", {8, 47, {}, {}}},
    MapAffix{"标记之", {8, {}, 36, {}}},
};

Json bonus_values(const Bonuses& bonuses) {
    auto result = Json::object();
    for (std::size_t i = 0; i < bonuses.size(); ++i) {
        result[bonus_fields[i]] = bonuses[i] ? Json(*bonuses[i]) : Json();
    }
    return result;
}

}

Json analyze_map_item(std::string_view clipboard) {
    const auto detection = parse_item_detection(clipboard, {.rarity = true, .corruption = true});
    if (detection.rarity != "rare" || detection.corrupted) return {};

    const auto item = parse_item(clipboard);
    if (item.item_class != "地图" && item.item_class != "Maps") return {};

    Bonuses totals{};
    auto rows = Json::array();
    for (const auto& affix : item.affixes) {
        const auto match = std::ranges::find(catalog, std::string_view(affix.name), &MapAffix::name);
        if (match == catalog.end()) continue;
        rows.push_back({{"name", match->name}, {"prefix", affix.prefix}, {"bonuses", bonus_values(match->bonuses)}});
        for (std::size_t i = 0; i < totals.size(); ++i) {
            if (const auto bonus = match->bonuses[i]) totals[i] = totals[i].value_or(0) + *bonus;
        }
    }
    return {{"status", "mapAnalysis"}, {"item", item.name}, {"rows", std::move(rows)}, {"totals", bonus_values(totals)}};
}

}
