#include "items.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <regex>
#include <span>

namespace poe {
namespace {

constexpr std::array map_bonuses{
    std::pair{"物品数量", "Item Quantity"}, std::pair{"物品稀有度", "Item Rarity"},
    std::pair{"更多地图", "More Maps"}, std::pair{"更多圣甲虫", "More Scarabs"},
    std::pair{"更多通货", "More Currency"}, std::pair{"更多丝线", "More Threads"},
};
constexpr std::array other_properties{
    std::pair{"地图阶级", "Map Tier"}, std::pair{"怪物群大小", "Monster Pack Size"},
    std::pair{"品质", "Quality"}, std::pair{"物品等级", "Item Level"},
    std::pair{"能量护盾", "Energy Shield"}, std::pair{"护甲", "Armour"},
    std::pair{"闪避值", "Evasion Rating"}, std::pair{"攻击速度", "Attacks per Second"},
};
const std::regex number_pattern(R"([+\-]?[0-9]+(?:\.[0-9]+)?)");
const std::regex condition_pattern(R"(^\s*(.*?)\s+(>=|<=|!=|==|=|>|<)\s+([+\-]?[0-9]+(?:\.[0-9]+)?)\s*$)");
const std::regex quantity_pattern(R"(^\s*([\d,]+)\s*/\s*[\d,]+)");

std::string trim(std::string_view raw) {
    const auto first = raw.find_first_not_of(" \t\r");
    if (first == std::string_view::npos) return {};
    return std::string(raw.substr(first, raw.find_last_not_of(" \t\r") - first + 1));
}

bool unidentified_tier(std::string_view line) {
    constexpr std::string_view label = "未鉴定";
    constexpr std::string_view tier_suffix = "阶";
    if (!line.starts_with(label)) return false;
    const auto qualifier = trim(line.substr(label.size()));
    auto detail = std::string_view(qualifier);
    if (detail.starts_with("（") && detail.ends_with("）")) {
        detail.remove_prefix(std::string_view("（").size());
        detail.remove_suffix(std::string_view("）").size());
    } else if (detail.starts_with('(') && detail.ends_with(')')) {
        detail.remove_prefix(1);
        detail.remove_suffix(1);
    } else {
        return false;
    }
    const auto tier = trim(detail);
    if (!tier.ends_with(tier_suffix)) return false;
    const auto number = trim(std::string_view(tier).substr(0, tier.size() - tier_suffix.size()));
    return number.size() == 1 && number.front() >= '1' && number.front() <= '5';
}

std::optional<double> extract_number(const std::string& value) {
    std::smatch match;
    if (!std::regex_search(value, match, number_pattern)) return std::nullopt;
    return std::stod(match[0].str());
}

void property(Item& item, const std::string& line) {
    const auto wide = line.find("：");
    const auto separator = std::min(wide, line.find(':'));
    if (separator == std::string::npos) return;
    const auto key = trim(std::string_view(line).substr(0, separator));
    const auto value = line.substr(separator + (separator == wide ? std::string_view("：").size() : 1));
    if (key == "堆叠数量" || key == "Stack Size") {
        std::smatch match;
        if (!std::regex_search(value, match, quantity_pattern)) return;
        auto quantity = match[1].str();
        std::erase(quantity, ',');
        item.quantity = std::stoi(quantity);
        return;
    }
    auto parsed = extract_number(value);
    if (!parsed) return;
    for (const auto& list : {std::span<const std::pair<const char*, const char*>>(map_bonuses), std::span<const std::pair<const char*, const char*>>(other_properties)}) {
        for (const auto& [zh, en] : list) {
            if (key != zh && key != en) continue;
            item.properties[zh] = *parsed;
            item.properties[en] = *parsed;
            return;
        }
    }
}

bool similar(std::string_view a, std::string_view b) {
    return !a.empty() && !b.empty() && (a.find(b) != a.npos || b.find(a) != b.npos);
}

bool compare(double actual, std::string_view op, double target, bool exact) {
    if (op == ">") return actual > target;
    if (op == ">=") return actual >= target;
    if (op == "<") return actual < target;
    if (op == "<=") return actual <= target;
    const bool equal = exact ? actual == target : std::abs(actual - target) < 0.01;
    if (op == "=" || op == "==") return equal;
    return op == "!=" && !equal;
}

bool condition_matches(const Item& item, const std::string& condition) {
    std::smatch parts;
    const bool numeric = std::regex_match(condition, parts, condition_pattern);
    auto name = numeric ? trim(parts[1].str()) : trim(condition);
    for (const auto& [zh, en] : map_bonuses) {
        if (!item.map || (name != zh && name != en)) continue;
        const auto it = item.properties.find(name);
        const double actual = it == item.properties.end() ? 0.0 : it->second;
        return numeric && compare(actual, parts[2].str(), std::stod(parts[3].str()), true);
    }
    for (const auto& affix : item.affixes) {
        if (!similar(affix.name, name) &&
            !std::ranges::any_of(affix.effects, [&](const auto& effect) { return similar(effect, name); })) continue;
        if (!numeric) return true;
        for (const auto& effect : affix.effects) {
            if (auto actual = extract_number(effect)) return compare(*actual, parts[2].str(), std::stod(parts[3].str()), false);
        }
        return false;
    }
    return false;
}

int count_matches(const Item& item, const Json& conditions) {
    if (!conditions.is_array()) return 0;
    return static_cast<int>(std::ranges::count_if(conditions, [&](const Json& condition) {
        return condition.is_string() && condition_matches(item, condition.get_ref<const std::string&>());
    }));
}

bool group_matches(const Item& item, const Json& include, const Json& options) {
    const auto& required = include.is_array() ? include : member(include, "and_affixes");
    const auto& alternative = member(include, "or_affixes");
    const auto& exclude = member(options, "exclude_affixes");
    const auto total = integer(options, "total_affix_count");
    if (required.is_array() && count_matches(item, required) != static_cast<int>(required.size())) return false;
    if (alternative.is_array() && !alternative.empty() &&
        count_matches(item, alternative) < integer(include, "or_min_count", 1)) return false;
    if (exclude.is_array() && !exclude.empty()) {
        const auto excluded = count_matches(item, exclude);
        const auto threshold = text(options, "exclude_logic", "or") == "and" ? static_cast<int>(exclude.size()) : 1;
        if (excluded >= threshold) return false;
    }
    return total <= 0 || static_cast<int>(item.affixes.size()) == total;
}

}

std::optional<ItemStatus> item_status_line(std::string_view line) {
    if (line == "未鉴定" || line == "Unidentified" || unidentified_tier(line)) return ItemStatus::unidentified;
    if (line == "已复制" || line == "镜像" || line == "Mirrored") return ItemStatus::mirrored;
    if (line == "已腐化" || line == "Corrupted") return ItemStatus::corrupted;
    if (line == "二次腐化" || line == "双倍腐化" || line == "Twice Corrupted") return ItemStatus::twice_corrupted;
    if (line == "分裂" || line == "Split") return ItemStatus::split;
    if (line == "破碎物品" || line == "破碎之物" || line == "分裂之物" || line == "Fractured Item") return ItemStatus::fractured;
    if (line == "忆境物品" || line == "Synthesised Item") return ItemStatus::synthesised;
    return std::nullopt;
}

std::optional<AffixKind> affix_header_kind(std::string_view line) {
    if (!line.starts_with('{')) return std::nullopt;
    const auto close = line.find('}');
    if (close == line.npos) return std::nullopt;
    const auto header = line.substr(1, close - 1);
    const auto prefix = std::min(header.find("前缀"), header.find("Prefix"));
    const auto suffix = std::min(header.find("后缀"), header.find("Suffix"));
    if (prefix == line.npos && suffix == line.npos) return std::nullopt;
    return prefix < suffix ? AffixKind::prefix : AffixKind::suffix;
}

bool AffixCountCheck::matches(const AffixCounts& counts) const {
    const auto matches_rule = [&](const AffixCountRule& rule) {
        const auto actual = rule.metric == AffixCountMetric::prefix ? counts.prefix :
            rule.metric == AffixCountMetric::suffix ? counts.suffix : counts.prefix + counts.suffix;
        return compare(static_cast<double>(actual), rule.op, rule.count, true);
    };
    return any ? std::ranges::any_of(rules, matches_rule) : std::ranges::all_of(rules, matches_rule);
}

Item parse_item(std::string_view content) {
    if (content.starts_with("\xef\xbb\xbf")) content.remove_prefix(3);
    Item item;
    item.rarity = item_rarity(content);
    const bool unique = item.rarity == "unique";
    const int name_line_limit = unique || item.rarity == "magic" || item.rarity == "rare" ? 2 : 1;
    int remaining_name_lines = name_line_limit;
    Affix* current = nullptr;
    bool before_sections = true;
    while (!content.empty()) {
        const auto end = content.find('\n');
        const auto line = trim(content.substr(0, end));
        if (end == std::string_view::npos) content = {};
        else content.remove_prefix(end + 1);
        if (line.empty()) continue;
        if (line.starts_with("--------")) {
            current = nullptr;
            before_sections = false;
        } else if (const auto kind = affix_header_kind(line)) {
            const bool prefix = *kind == AffixKind::prefix;
            const auto start = line.find('"');
            const auto end_name = start == line.npos ? line.npos : line.find('"', start + 1);
            item.affixes.push_back({end_name == line.npos ? (prefix ? "prefix" : "suffix") : line.substr(start + 1, end_name - start - 1), {}, prefix});
            current = &item.affixes.back();
        } else if (line.starts_with("{")) {
            current = nullptr;
        } else if (current && !line.starts_with("（")) {
            current->effects.push_back(line);
        } else if (line.starts_with("物品类别") || line.starts_with("Item Class")) {
            item.recognized = true;
            item.map = line.find("地图") != line.npos || line.find("Map") != line.npos;
            const auto wide = line.find("：");
            const auto separator = std::min(wide, line.find(':'));
            if (separator != line.npos) {
                item.item_class = trim(std::string_view(line).substr(separator + (separator == wide ? std::string_view("：").size() : 1)));
            }
        } else if (!before_sections) {
            property(item, line);
        } else if (item_rarity_field(line)) {
            item.name.clear();
            item.unique_name.reset();
            item.has_base_line = false;
            remaining_name_lines = name_line_limit;
        } else if (remaining_name_lines > 0 && line.find(':') == line.npos && line.find("：") == line.npos) {
            item.has_base_line = !item.name.empty();
            if (unique && item.has_base_line) {
                item.unique_name = UniqueItemName{item.name, line};
                item.name += ' ';
                item.name += line;
            } else {
                item.name = line;
            }
            --remaining_name_lines;
        }
    }
    item.recognized = item.recognized || item.rarity.has_value() || item.quantity.has_value();
    return item;
}

bool matches_reforge(const Item& item, const Json& settings) {
    if (!item.recognized) return false;
    const auto& include = member(settings, "include_affixes");
    const auto& groups = member(include, "condition_groups");
    if (groups.is_array()) {
        return std::ranges::any_of(groups, [&](const auto& group) { return group_matches(item, group, group); });
    }
    return group_matches(item, include, settings);
}

std::string map_bonus_summary(const Item& item) {
    if (!item.map) return {};
    std::string summary;
    for (const auto& [name, _] : map_bonuses) {
        const auto value = item.properties.find(name);
        if (value == item.properties.end()) continue;
        if (!summary.empty()) summary += "，";
        summary += std::string(name) + " " + Json(value->second).dump() + "%";
    }
    return summary;
}

}
