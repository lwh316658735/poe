#pragma once

#include "workflow.hpp"

#include <map>

namespace poe {

enum class AffixKind { prefix, suffix };
std::optional<AffixKind> affix_header_kind(std::string_view line);

enum class AffixCountMetric { prefix, suffix, total };
struct AffixCountRule {
    AffixCountMetric metric;
    std::string op;
    int count;
};

struct AffixCountCheck {
    bool any = false;
    std::vector<AffixCountRule> rules;
    bool matches(const AffixCounts& counts) const;
};

struct Affix {
    std::string name;
    std::vector<std::string> effects;
    bool prefix;
};

struct Item {
    bool recognized = false;
    bool map = false;
    std::string name;
    std::optional<std::string> rarity;
    std::optional<int> quantity;
    std::map<std::string, double> properties;
    std::vector<Affix> affixes;
};

Item parse_item(std::string_view content);
bool matches_reforge(const Item& item, const Json& settings);
std::string map_bonus_summary(const Item& item);

}
