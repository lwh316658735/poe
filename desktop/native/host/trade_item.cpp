#include "trade_item.hpp"
#include "../task_execution.hpp"

#include <algorithm>
#include <array>
#include <charconv>
#include <cmath>
#include <regex>

namespace poe {
namespace {

constexpr std::string_view unmodified_rarity = "normal";
constexpr std::string_view foulborn_header = "秽生传奇词缀";

struct ModifierCategory { std::string_view id, zh, en; };
constexpr std::array categories{
    ModifierCategory{"fractured", "破碎", "fractured"},
    ModifierCategory{"fractured", "破裂", "fractured"}, ModifierCategory{"fractured", "分裂", "fractured"},
    ModifierCategory{"crafted", "大师级", "crafted"}, ModifierCategory{"crafted", "工艺", "crafted"},
    ModifierCategory{"enchant", "附魔", "enchant"},
    ModifierCategory{"implicit", "基底", "implicit"}, ModifierCategory{"implicit", "隐式", "implicit"},
    ModifierCategory{"imbued", "灌注", "imbued"}, ModifierCategory{"scourge", "异度天灾", "scourge"},
    ModifierCategory{"veiled", "影匿", "veiled"}, ModifierCategory{"veiled", "隐匿", "veiled"},
    ModifierCategory{"crucible", "古神熔炉", "crucible"}, ModifierCategory{"mercenary", "佣兵", "mercenary"},
    ModifierCategory{"delve", "地心", "delve"}, ModifierCategory{"ultimatum", "致命贪婪", "ultimatum"},
    ModifierCategory{"sanctum", "禁域", "sanctum"}, ModifierCategory{"explicit", "前缀", "prefix"},
    ModifierCategory{"explicit", "后缀", "suffix"}, ModifierCategory{"explicit", "外延", "explicit"},
    ModifierCategory{"explicit", "传奇属性", "unique modifier"},
    ModifierCategory{"explicit", foulborn_header, "foulborn unique modifier"},
};

std::string_view trim(std::string_view value) {
    const auto first = value.find_first_not_of(" \t\r\n");
    return first == value.npos ? std::string_view{} : value.substr(first, value.find_last_not_of(" \t\r\n") - first + 1);
}

std::string_view take_line(std::string_view& content) {
    const auto end = content.find('\n');
    const auto line = trim(content.substr(0, end));
    content = end == content.npos ? std::string_view{} : content.substr(end + 1);
    return line;
}

std::string_view category_of(std::string_view title) {
    // 词缀名称本身也可能含有“破碎”等字样，来源标记在引号之前。
    auto lower = std::string(title.substr(0, title.find('"')));
    for (auto& ch : lower) if (ch >= 'A' && ch <= 'Z') ch += 'a' - 'A';
    for (const auto& category : categories) {
        if (lower.find(category.zh) != lower.npos || lower.find(category.en) != lower.npos) return category.id;
    }
    return {};
}

std::string_view tag_category(std::string_view line) {
    const auto suffix = line.rfind('(');
    if (suffix != line.npos && line.ends_with(')')) return category_of(line.substr(suffix + 1, line.size() - suffix - 2));
    const auto wide = line.rfind("（");
    if (wide != line.npos && line.ends_with("）")) return category_of(line.substr(wide + 3, line.size() - wide - 6));
    return {};
}

std::string_view property_label(std::string_view line) {
    const auto colon = std::min(line.find(':'), line.find("："));
    if (colon == line.npos) return {};
    const auto label = line.substr(0, colon);
    const auto qualifier = std::min(label.find('('), label.find("（"));
    return trim(label.substr(0, qualifier));
}

bool property_section(std::string_view key) {
    constexpr std::array keys{"需求", "物品等级", "等级", "品质", "堆叠数量", "插槽", "护甲", "闪避值", "能量护盾",
        "格挡几率", "物理伤害", "元素伤害", "混沌伤害", "攻击速度", "攻击暴击率", "暴击率", "武器范围", "地图阶级", "地图等级",
        "物品数量", "物品稀有度", "怪物群大小", "出售获得通货", "状态", "备注", "Requirements", "Item Level", "Level",
        "Quality", "Stack Size", "Sockets", "Armour", "Evasion Rating", "Energy Shield", "Chance to Block", "Physical Damage",
        "Elemental Damage", "Chaos Damage", "Attacks per Second", "Critical Strike Chance", "Weapon Range", "Map Tier",
        "Item Quantity", "Item Rarity", "Monster Pack Size", "Note"};
    return std::ranges::find(keys, key) != keys.end();
}

bool description_section(std::string_view line, std::string_view label) {
    constexpr std::array labels{"物品描述", "描述", "物品说明", "说明", "背景描述", "背景文字",
        "Description", "Item Description", "Flavour Text", "Flavor Text"};
    if (std::ranges::find(labels, label.empty() ? line : label) != labels.end()) return true;

    constexpr std::array quotes{std::pair{"“", "”"}, std::pair{"「", "」"},
        std::pair{"『", "』"}, std::pair{"\"", "\""}};
    for (const auto& [opening, closing] : quotes) {
        if (!line.starts_with(opening)) continue;
        const auto rest = line.substr(std::string_view(opening).size());
        const auto end = rest.find(closing);
        return end == rest.npos || trim(rest.substr(end + std::string_view(closing).size())).empty();
    }
    return false;
}

bool modifier_header(std::string_view line) {
    return line.starts_with('{') && line.ends_with('}');
}

bool has_modifier_header(std::string_view content, std::string_view title = {}) {
    while (!content.empty()) {
        const auto line = take_line(content);
        if (!modifier_header(line)) continue;
        if (title.empty() || trim(line.substr(1, line.size() - 2)) == title) return true;
    }
    return false;
}

bool modifier_note(std::string_view line) {
    const bool wide = line.starts_with("（");
    const std::string_view opening = wide ? "（" : "(";
    const std::string_view closing = wide ? "）" : ")";
    if (!line.starts_with(opening) || !line.ends_with(closing)) return false;

    std::size_t depth = 0;
    while (!line.empty()) {
        if (line.starts_with(opening)) {
            ++depth;
            line.remove_prefix(opening.size());
        } else if (line.starts_with(closing)) {
            line.remove_prefix(closing.size());
            if (--depth == 0) return line.empty();
        } else {
            line.remove_prefix(1);
        }
    }
    return false;
}

bool remove_fixed_value_marker(std::string_view& line) {
    for (const auto marker : {std::string_view("数值不可调整"), std::string_view("数值不可缩放"),
             std::string_view("Unscalable Value")}) {
        if (!line.ends_with(marker)) continue;
        auto effect = trim(line.substr(0, line.size() - marker.size()));
        constexpr std::string_view separator = "—";
        if (!effect.ends_with(separator)) continue;
        while (effect.ends_with(separator)) effect.remove_suffix(separator.size());
        line = trim(effect);
        return true;
    }
    return false;
}

void replace_all(std::string& text, std::string_view from, std::string_view to) {
    for (std::size_t at = 0; (at = text.find(from, at)) != text.npos; at += to.size()) {
        text.replace(at, from.size(), to);
    }
}

void normalize_socketed_support(std::string& value) {
    constexpr std::string_view game_prefix = "此物品上的技能石受到";
    constexpr std::string_view catalog_prefix = "镶嵌的宝石被";
    if (!value.ends_with("辅助")) return;
    if (value.starts_with(game_prefix)) value.replace(0, game_prefix.size(), catalog_prefix);
    if (!value.starts_with(catalog_prefix)) return;
    replace_all(value, "级的", "级");
    replace_all(value, "(辅)辅助", "辅助");
}

std::string normalize(std::string value) {
    for (const auto& [from, to] : {std::pair{"（", "("}, {"）", ")"}, {"：", ":"}, {"％", "%"},
             {"＋", "+"}, {"−", "-"}, {"–", "-"}, {"－", "-"}, {"　", " "}}) replace_all(value, from, to);
    std::erase_if(value, [](char ch) { return ch == ' ' || ch == '\t' || ch == '\r'; });
    normalize_socketed_support(value);
    return value;
}

std::string parse_roll_text(std::string_view line, bool& has_roll_range) {
    auto text = normalize(std::string(line));
    if (!tag_category(text).empty()) text.resize(text.rfind('('));
    static const std::regex roll_annotation(R"(([0-9])\([+-]?[0-9]+(?:\.[0-9]+)?(-[+-]?[0-9]+(?:\.[0-9]+)?)?\))");
    std::string input;
    std::size_t start = 0;
    for (auto match = std::sregex_iterator(text.begin(), text.end(), roll_annotation); match != std::sregex_iterator{}; ++match) {
        const auto at = static_cast<std::size_t>(match->position());
        input.append(text, start, at + 1 - start);
        start = at + match->length();
        has_roll_range = has_roll_range || (*match)[2].matched;
    }
    input.append(text, start);
    return input;
}

TradeEffect parse_effect(std::string_view line, std::string_view header) {
    const bool bounds_locked = remove_fixed_value_marker(line);
    const auto tag = tag_category(line);
    const auto source = category_of(header);
    const auto category = tag.empty() || source == "fractured" ? source : tag;
    bool has_roll_range = false;
    auto match_text = parse_roll_text(line, has_roll_range);
    return {std::string(line), std::move(match_text), std::string(category), {}, {}, bounds_locked, has_roll_range};
}

void read_modifiers(TradeDraft& draft, std::string_view content) {
    std::string_view header;
    std::size_t group = 0;
    bool metadata = false;
    bool item_level_seen = false;
    bool section_has_explicit = false;
    bool after_explicit = false;
    const bool unique = draft.rarity == "unique";
    const bool detailed = has_modifier_header(content);
    while (!content.empty()) {
        const auto line = take_line(content);
        if (line.empty() || modifier_note(line)) continue;
        if (const auto status = item_status_line(line)) {
            draft.statuses.insert(*status);
            if (status == ItemStatus::twice_corrupted) draft.statuses.insert(ItemStatus::corrupted);
            continue;
        }
        if (line.starts_with("--------")) {
            after_explicit = after_explicit || section_has_explicit;
            section_has_explicit = false;
            ++group;
            header = {};
            metadata = false;
            continue;
        }
        if (modifier_header(line)) {
            ++group;
            header = line;
            metadata = false;
            continue;
        }
        const auto label = header.empty() ? property_label(line) : std::string_view{};
        item_level_seen = item_level_seen || label == "物品等级" || label == "Item Level";
        if (metadata) continue;
        if (header.empty() && (description_section(line, label) || property_section(label))) {
            metadata = true;
            continue;
        }
        auto effect = parse_effect(line, header);
        // Detailed text marks each effect. Basic unique text places flavour after the explicit effects.
        // After an unidentified marker, any visible effects need a header or tag to distinguish them from usage text.
        if (header.empty() && effect.category.empty() &&
            (detailed || (unique && after_explicit) || draft.statuses.contains(ItemStatus::unidentified))) continue;
        if (unique && effect.category != "implicit" && effect.category != "enchant" &&
            (!header.empty() || item_level_seen || !effect.category.empty())) section_has_explicit = true;
        const auto kind = affix_header_kind(header);
        // The base properties header can contain several separate modifiers.
        if ((kind || category_of(header) == "explicit") && !draft.modifiers.empty() && draft.modifiers.back().group == group) {
            draft.modifiers.back().effects.push_back(std::move(effect));
        } else {
            draft.modifiers.push_back({{std::move(effect)}, group, !header.empty(), kind});
        }
    }
}

struct Rolls { std::size_t count = 0; double first = 0, second = 0; };
constexpr std::array negative_stats{
    std::pair<std::string_view, std::string_view>{"提高", "降低"},
    std::pair<std::string_view, std::string_view>{"延长", "缩短"},
    std::pair<std::string_view, std::string_view>{"加快", "减慢"},
};

std::optional<bool> consume_stat_literal(std::string_view& input, std::string_view literal, bool allow_reduction) {
    if (literal.ends_with('+')) literal.remove_suffix(1);
    if (input.starts_with(literal)) {
        input.remove_prefix(literal.size());
        return false;
    }
    if (!allow_reduction) return std::nullopt;
    for (const auto& [increase, reduction] : negative_stats) {
        if (!literal.ends_with(increase)) continue;
        const auto prefix = literal.substr(0, literal.size() - increase.size());
        if (!input.starts_with(prefix) || !input.substr(prefix.size()).starts_with(reduction)) continue;
        input.remove_prefix(prefix.size() + reduction.size());
        return true;
    }
    return std::nullopt;
}

std::optional<Rolls> match_format(std::string_view format, std::string_view input, bool allow_reduction) {
    Rolls rolls;
    for (auto placeholder = format.find('#'); placeholder != format.npos; placeholder = format.find('#')) {
        const auto reduced = consume_stat_literal(input, format.substr(0, placeholder), allow_reduction);
        if (!reduced) return std::nullopt;
        if (input.starts_with('+')) input.remove_prefix(1);
        if (input.empty()) return std::nullopt;
        double value = 0;
        const auto parsed = std::from_chars(input.data(), input.data() + input.size(), value, std::chars_format::fixed);
        if (parsed.ec != std::errc{} || !std::isfinite(value)) return std::nullopt;
        if (*reduced) value = -std::abs(value);
        if (++rolls.count == 1) rolls.first = value;
        if (rolls.count == 2) rolls.second = value;
        input.remove_prefix(parsed.ptr - input.data());
        format.remove_prefix(placeholder + 1);
    }
    if (format != input) return std::nullopt;
    return rolls;
}

std::optional<double> default_minimum(const Rolls& rolls, std::string_view format) {
    if (rolls.count == 1) return rolls.first;
    if (rolls.count == 2 && format.find("#-#") != format.npos &&
        (format.find("伤害") != format.npos || format.find("Damage") != format.npos)) {
        return rolls.first / 2 + rolls.second / 2;
    }
    return std::nullopt;
}

std::optional<double> bound(const Json& selected, std::string_view key) {
    const auto& field = member(selected, key);
    if (field.is_null()) return std::nullopt;
    if (!field.is_number() || !std::isfinite(field.get<double>())) throw std::runtime_error("词缀上下限必须为有效数字。");
    return field.get<double>();
}

TradeStatFilter selected_stat(const TradeEffect& effect, const Json* selected, bool alternate) {
    const auto& ids = alternate ? effect.alternate_stat_ids : effect.stat_ids;
    if (!selected || effect.bounds_locked || !effect.has_roll_range) return {ids, effect.minimum, {}};
    TradeStatFilter filter{ids, bound(*selected, "min"), bound(*selected, "max")};
    if (!effect.minimum && (filter.min || filter.max)) throw std::runtime_error("所选词缀没有数值筛选项。");
    if (filter.min && filter.max && *filter.min > *filter.max) throw std::runtime_error("词缀下限不能大于上限。");
    return filter;
}

void add_stat_filter(std::vector<TradeStatFilter>& filters, TradeStatFilter filter) {
    const auto current = std::ranges::find(filters, filter.ids, &TradeStatFilter::ids);
    if (current == filters.end()) {
        filters.push_back(std::move(filter));
        return;
    }
    // Repeated rows with the same candidates share both selected constraints.
    if (filter.min && (!current->min || *filter.min > *current->min)) current->min = filter.min;
    if (filter.max && (!current->max || *filter.max < *current->max)) current->max = filter.max;
    if (current->min && current->max && *current->min > *current->max) {
        throw std::runtime_error("相同词缀的数值范围有冲突。");
    }
}

bool use_alternate_source(const TradeModifier& modifier, const Json& selected, bool unique) {
    const auto& input = member(selected, "fractured");
    if (selected.contains("fractured") && !input.is_boolean()) throw std::runtime_error("破碎选项无效。");
    const bool fractured = input.is_boolean() ? input.get<bool>() : !unique && modifier.fractured();
    if (unique && fractured) throw std::runtime_error("传奇物品不能筛选破碎词缀。");
    if (fractured == modifier.fractured()) return false;
    if (!modifier.can_toggle_fracture()) throw std::runtime_error("该词缀没有对应的普通或破碎筛选项。");
    return true;
}

void add_selected_modifier(TradeSearch& search, const TradeDraft& draft, const Json& selected) {
    const auto& row = member(selected, "rowId");
    if (!row.is_number_integer() || row < 0 || row >= draft.modifiers.size()) throw std::runtime_error("词缀选项已失效。");
    const auto& modifier = draft.modifiers[row.get<std::size_t>()];
    const auto& effects = modifier.effects;
    const bool alternate = use_alternate_source(modifier, selected, search.rarity == "unique");
    if (std::ranges::none_of(effects, [](const auto& effect) { return !effect.stat_ids.empty(); })) {
        throw std::runtime_error("所选词缀暂不可筛选。");
    }
    std::vector<const Json*> bounds(effects.size());
    if (effects.size() == 1) bounds.front() = &selected;
    const auto& values = member(selected, "effects");
    if (!values.is_null()) {
        if (!values.is_array() || values.size() > effects.size()) throw std::runtime_error("词缀效果选项无效。");
        for (const auto& value : values) {
            const auto& id = member(value, "effectId");
            if (!id.is_number_integer() || id < 0 || id >= effects.size()) throw std::runtime_error("词缀效果选项已失效。");
            const auto index = id.get<std::size_t>();
            if (bounds[index]) throw std::runtime_error("词缀效果选项重复。");
            bounds[index] = &value;
        }
    }
    for (std::size_t i = 0; i < effects.size(); ++i) {
        if (!effects[i].stat_ids.empty()) add_stat_filter(search.stats, selected_stat(effects[i], bounds[i], alternate));
    }
}

std::string_view modifier_section(const TradeModifier& modifier) {
    if (modifier.effects.front().category == "implicit") return "base";
    if (modifier.affix_kind == AffixKind::prefix) return "prefix";
    if (modifier.affix_kind == AffixKind::suffix) return "suffix";
    return "affix";
}

Json effect_state(const TradeEffect& effect) {
    Json state{{"text", effect.text}, {"filterable", !effect.stat_ids.empty()}, {"boundsLocked", effect.bounds_locked}};
    if (effect.minimum && effect.has_roll_range) state["defaultMin"] = *effect.minimum;
    return state;
}

std::string default_trade_rarity(const TradeDraft& draft) {
    if (draft.gem) return "any";
    if (draft.rarity != "unique" && draft.modifiers.empty() && !draft.statuses.contains(ItemStatus::unidentified)) {
        return std::string(unmodified_rarity);
    }
    return draft.rarity.value_or("any");
}

bool allows_mirrored_filter(const TradeDraft& draft, std::string_view rarity) {
    return draft.rarity != "unique" && rarity != "unique";
}

bool allows_status(const TradeDraft& draft, std::string_view rarity, ItemStatus status) {
    if (draft.gem) return status == ItemStatus::corrupted || status == ItemStatus::twice_corrupted;
    if (status == ItemStatus::synthesised) return draft.statuses.contains(status);
    return status != ItemStatus::mirrored || allows_mirrored_filter(draft, rarity);
}

void remove_synthesis_marker(std::string& name) {
    constexpr std::string_view marker = "忆境";
    const auto at = name.find(marker);
    if (at == name.npos || (at && name[at - 1] != ' ' && name[at - 1] != '\t')) return;
    const auto after = at + marker.size();
    const auto base = name.find_first_not_of(" \t", after);
    if (base != name.npos && base > after) name.erase(at, base - at);
}

void normalize_trade_name(TradeDraft& draft, std::string_view content) {
    constexpr std::string_view foulborn = "秽生";
    auto& first = draft.unique_name ? draft.unique_name->name : draft.item;
    if (draft.rarity == "unique" && first.starts_with(foulborn) && has_modifier_header(content, foulborn_header)) {
        const auto start = first.find_first_not_of(" \t", foulborn.size());
        if (start != first.npos) first.erase(0, start);
    }
    if (draft.statuses.contains(ItemStatus::synthesised)) {
        remove_synthesis_marker(first);
        if (draft.unique_name) remove_synthesis_marker(draft.unique_name->base_type);
    }
    // 传奇查询分别提交名称和底材，浮窗也使用这两个字段生成标题。
    if (draft.unique_name) draft.item = first + " " + draft.unique_name->base_type;
}

std::string_view trade_base_type(std::string_view name) {
    constexpr std::array prefixes{std::string_view{"精良的"}, std::string_view{"Superior "}};
    for (const auto prefix : prefixes) {
        if (name.size() > prefix.size() && name.starts_with(prefix)) return trim(name.substr(prefix.size()));
    }
    return name;
}

std::string_view magic_base_type(std::string_view name, std::span<const Affix> affixes) {
    if (affixes.empty()) return {};
    std::vector<std::string_view> titles;
    for (const auto& affix : affixes) {
        const auto title = trim(affix.name);
        if (title.empty() || title == "prefix" || title == "suffix") return {};
        titles.push_back(title);
    }
    // 国服后缀也可能在底材前面，标题顺序与名称中的顺序不一定一致。
    std::ranges::sort(titles, std::greater{}, &std::string_view::size);
    while (!titles.empty()) {
        const auto match = std::ranges::find_if(titles, [&](auto title) {
            return name.starts_with(title) || name.ends_with(title);
        });
        if (match == titles.end() || (name.starts_with(*match) && name.ends_with(*match))) return {};
        if (name.starts_with(*match)) name.remove_prefix(match->size());
        else name.remove_suffix(match->size());
        name = trim(name);
        titles.erase(match);
    }
    return name;
}

void read_equipment_base(TradeDraft& draft, const Item& item) {
    if (draft.kind != TradeItemKind::standard || !draft.rarity || draft.rarity == "unique") return;
    const bool plain = item.has_base_line || draft.rarity == "normal" || draft.statuses.contains(ItemStatus::unidentified);
    std::string_view base;
    if (plain) base = trade_base_type(draft.item);
    else if (draft.rarity == "magic") base = magic_base_type(trade_base_type(draft.item), item.affixes);
    if (base.empty()) {
        draft.name_match = TradeNameMatch::needs_catalog;
        draft.item_class = item.item_class;
        return;
    }
    draft.item = base;
    // 无空格的词缀去掉后，紧邻它的“忆境 ”才会成为独立的名称前缀。
    if (!plain && draft.statuses.contains(ItemStatus::synthesised)) remove_synthesis_marker(draft.item);
    draft.name_match = TradeNameMatch::base_type;
}

void apply_unique_name(TradeSearch& search, const TradeDraft& draft, const Json& params) {
    search.unique_name = draft.unique_name;
    if (!draft.unique_names) return;
    const auto& names = *draft.unique_names;
    const auto& input = member(params, "uniqueName");
    if (!input.is_null() && !input.is_string()) throw std::runtime_error("传奇名称无效。");
    const auto value = input.is_string() ? trim(input.get_ref<const std::string&>()) : std::string_view{};
    if (value.empty() || value == names.base_type || value == draft.item) {
        search.base_type = names.base_type;
        return;
    }
    auto match = std::ranges::find(names.options, value, &TradeUniqueOption::label);
    if (match == names.options.end()) {
        match = std::ranges::find_if(names.options, [&](const auto& option) {
            return option.name == value && option.discriminator.empty();
        });
    }
    if (match == names.options.end()) throw std::runtime_error("请选择同底材的传奇名称，或清空名称按底材查价。");
    search.unique_name = UniqueItemName{match->name, names.base_type};
    search.unique_discriminator = match->discriminator;
    search.item = match->label;
}

std::set<ItemStatus> selected_statuses(const Json& params) {
    const auto& fields = member(params, "statusFilters");
    std::set<ItemStatus> selected;
    if (fields.is_null()) return selected;
    if (!fields.is_array() || fields.size() > trade_status_filters.size()) throw std::runtime_error("物品状态选项无效。");
    for (const auto& field : fields) {
        if (!field.is_string()) throw std::runtime_error("物品状态选项无效。");
        const auto filter = std::ranges::find(trade_status_filters, field.get_ref<const std::string&>(), &TradeStatusFilter::field);
        if (filter == trade_status_filters.end()) throw std::runtime_error("物品状态选项无效。");
        selected.insert(filter->status);
    }
    return selected;
}

TradeItemKind trade_item_kind(std::string_view item_class, std::string_view rarity_label) {
    constexpr std::array unavailable_classes{"地图碎片", "Map Fragments", "通货", "Currency", "可堆叠通货", "Stackable Currency"};
    if (rarity_label == "通货" || rarity_label == "Currency" ||
        std::ranges::find(unavailable_classes, item_class) != unavailable_classes.end()) return TradeItemKind::unavailable;
    if (item_class == "地图" || item_class == "Maps") return TradeItemKind::map;
    constexpr std::array support_classes{"辅助宝石", "辅助技能宝石", "辅助技能石", "辅助技能", "Support Gems"};
    if (std::ranges::find(support_classes, item_class) != support_classes.end()) return TradeItemKind::support_gem;
    constexpr std::array skill_classes{"技能宝石", "主动技能宝石", "技能石", "主动技能石", "Skill Gems", "Active Skill Gems"};
    if (std::ranges::find(skill_classes, item_class) != skill_classes.end() ||
        rarity_label == "宝石" || rarity_label == "技能宝石" || rarity_label == "Gem") return TradeItemKind::skill_gem;
    return TradeItemKind::standard;
}

std::optional<int> gem_property_value(std::string_view line) {
    const auto wide = line.find("：");
    const auto separator = std::min(wide, line.find(':'));
    if (separator == line.npos) return std::nullopt;
    auto value = trim(line.substr(separator + (separator == wide ? std::string_view("：").size() : 1)));
    if (value.starts_with('+')) value.remove_prefix(1);
    if (value.empty()) return std::nullopt;
    int result = 0;
    const auto parsed = std::from_chars(value.data(), value.data() + value.size(), result);
    if (parsed.ec != std::errc{} || result < 0) return std::nullopt;
    return result;
}

void read_gem_properties(TradeGemValues& values, std::string_view content) {
    while (!content.empty()) {
        const auto line = take_line(content);
        if (line.starts_with("--------")) break;
        const auto label = property_label(line);
        if (label == "需求" || label == "Requirements") break;
        if (label == "等级" || label == "Level") {
            if (auto level = gem_property_value(line); level && *level > 0) values.level = level;
        }
        if (label == "品质" || label == "Quality") values.quality = gem_property_value(line).value_or(0);
    }
}

void read_gem(TradeDraft& draft, std::string_view content) {
    auto& gem = draft.gem.emplace();
    const bool skill = draft.kind == TradeItemKind::skill_gem;
    const auto name = trade_base_type(draft.item);
    const auto base = skill ? vaal_gem_base_type(name) : std::nullopt;
    const std::string normal(base.value_or(name));
    gem.normal = {normal, normal, {}};
    if (base) gem.vaal_type = TradeGemType{std::string(name), std::string(name), {}};
    gem.vaal = base.has_value();
    read_gem_properties(gem.values, content);
    bool section_start = false;
    while (!content.empty()) {
        const auto line = take_line(content);
        if (line.empty()) continue;
        if (line.starts_with("--------")) { section_start = true; continue; }
        if (skill && section_start && !gem.vaal) {
            if (const auto vaal_base = vaal_gem_base_type(line)) {
                gem.vaal = true;
                // A transfigured gem can name a different base in its Vaal skill section.
                if (*vaal_base == normal) gem.vaal_type = TradeGemType{std::string(line), std::string(line), {}};
            }
        }
        section_start = false;
        if (const auto status = item_status_line(line); status == ItemStatus::corrupted || status == ItemStatus::twice_corrupted) {
            draft.statuses.insert(*status);
        }
    }
    if (gem.vaal || draft.statuses.contains(ItemStatus::twice_corrupted)) draft.statuses.insert(ItemStatus::corrupted);
}

void apply_gem_search(TradeSearch& search, const TradeGem& gem, const Json& params) {
    const auto& option = member(params, "gemVaal");
    if (!option.is_null() && !option.is_boolean()) throw std::runtime_error("瓦尔筛选选项无效。");
    const bool vaal = option.is_boolean() ? option.get<bool>() : gem.vaal;
    if (vaal && !gem.vaal_type) throw std::runtime_error("物品目录暂未确认这颗宝石的瓦尔版本。");
    const auto& type = vaal ? *gem.vaal_type : gem.normal;
    search.gem = TradeGemSearch{gem.values, type, vaal};
    search.item = type.label;
}

}

std::string TradeModifier::text() const {
    std::string result;
    for (const auto& effect : effects) {
        if (!result.empty()) result += '\n';
        result += effect.text;
    }
    return result;
}

bool TradeModifier::fractured() const {
    return effects.front().category == "fractured";
}

bool TradeModifier::can_toggle_fracture() const {
    // 同一词缀中能筛选的效果必须一起切换，未匹配的说明行不参与查询。
    bool available = false;
    for (const auto& effect : effects) {
        if (effect.stat_ids.empty()) continue;
        if (effect.alternate_stat_ids.empty()) return false;
        available = true;
    }
    return available;
}

TradeDraft read_trade_item(std::string_view clipboard) {
    auto item = parse_item(clipboard);
    TradeDraft draft{std::move(item.name), std::move(item.rarity), {}, {}, {}};
    draft.unique_name = std::move(item.unique_name);
    if (clipboard.starts_with("\xef\xbb\xbf")) clipboard.remove_prefix(3);
    std::string_view header_name;
    while (!clipboard.empty()) {
        const auto line = take_line(clipboard);
        if (line.starts_with("--------")) break;
        if (const auto field = item_rarity_field(line)) {
            draft.rarity_label = *field;
            header_name = {};
        } else if (!draft.rarity_label.empty() && header_name.empty()) {
            header_name = line;
        }
    }
    draft.kind = trade_item_kind(item.item_class, draft.rarity_label);
    if (draft.kind == TradeItemKind::unavailable) return draft;
    const bool is_gem = draft.kind == TradeItemKind::skill_gem || draft.kind == TradeItemKind::support_gem;
    if (is_gem && !header_name.empty()) draft.item = header_name;
    if (draft.item.empty() || (item.item_class.empty() && !draft.rarity)) {
        throw std::runtime_error("未复制到可查价的物品，请把鼠标对准游戏中的物品再试。");
    }
    if (is_gem) {
        read_gem(draft, clipboard);
        return draft;
    }
    read_modifiers(draft, clipboard);
    normalize_trade_name(draft, clipboard);
    read_equipment_base(draft, item);
    if (draft.rarity == "unique" && !draft.unique_name && draft.statuses.contains(ItemStatus::unidentified)) {
        draft.unique_names = TradeUniqueNames{std::string(trade_base_type(draft.item))};
    }
    return draft;
}

Json trade_draft_state(const TradeDraft& draft, std::string_view id) {
    const auto rarity = default_trade_rarity(draft);
    auto modifiers = Json::array();
    for (std::size_t row = 0; row < draft.modifiers.size(); ++row) {
        const auto& mod = draft.modifiers[row];
        auto entry = effect_state(mod.effects.front());
        if (mod.effects.size() > 1) {
            auto effects = Json::array();
            for (const auto& effect : mod.effects) effects.push_back(effect_state(effect));
            entry = {{"text", mod.text()}, {"effects", std::move(effects)}, {"filterable",
                std::ranges::any_of(mod.effects, [](const auto& effect) { return !effect.stat_ids.empty(); })}};
        }
        entry["rowId"] = row;
        entry["section"] = modifier_section(mod);
        const bool can_toggle = mod.can_toggle_fracture();
        if (rarity != "unique" && (mod.fractured() || can_toggle)) {
            entry["fractured"] = mod.fractured();
            entry["canToggleFracture"] = can_toggle;
        }
        modifiers.push_back(std::move(entry));
    }
    auto statuses = Json::array();
    for (const auto& filter : trade_status_filters) {
        if (!allows_status(draft, rarity, filter.status)) continue;
        statuses.push_back({{"id", filter.field}, {"label", filter.label}, {"selected", draft.statuses.contains(filter.status)}});
    }
    Json state{{"status", "ready"}, {"id", id}, {"item", draft.item}, {"rarity", rarity},
        {"rarityLabel", draft.rarity_label}, {"modifierMode", draft.kind == TradeItemKind::map ? "unselected" : "selected"},
        {"modifiers", std::move(modifiers)}, {"catalogWarning", draft.catalog_warning}, {"statusFilters", std::move(statuses)}};
    if (draft.unique_names) {
        const auto& names = *draft.unique_names;
        auto options = Json::array();
        for (const auto& option : names.options) options.push_back({{"name", option.name}, {"label", option.label}});
        state["uniqueNames"] = {{"baseType", names.base_type}, {"options", std::move(options)}, {"unavailable", names.unavailable}};
    }
    if (draft.gem) {
        const auto& gem = *draft.gem;
        state["gem"] = {{"quality", gem.values.quality}, {"vaal", gem.vaal}, {"canSelectVaal", gem.vaal || gem.vaal_type.has_value()}};
        if (gem.values.level) state["gem"]["level"] = *gem.values.level;
    }
    return state;
}

TradeSearch prepare_trade_search(const TradeDraft& draft, std::string league, const Json& params) {
    if (draft.kind == TradeItemKind::unavailable) throw std::runtime_error("该物品类别不提供查价。");
    const bool unique = draft.rarity == "unique";
    const auto rarity = unique || draft.modifiers.empty() ? default_trade_rarity(draft) : text(params, "rarity");
    if (rarity != "any" && !valid_rarity(rarity)) throw std::runtime_error("所选稀有度无效。");
    TradeSearch search{text(params, "league", std::move(league)), draft.item, {}, {}};
    if (draft.name_match == TradeNameMatch::base_type) search.base_type = draft.item;
    apply_unique_name(search, draft, params);
    if (draft.gem) apply_gem_search(search, *draft.gem, params);
    if (rarity != "any") search.rarity = rarity;
    auto checked = selected_statuses(params);
    if (search.gem && (search.gem->vaal || checked.contains(ItemStatus::twice_corrupted))) checked.insert(ItemStatus::corrupted);
    for (const auto& filter : trade_status_filters) {
        if (!allows_status(draft, rarity, filter.status)) continue;
        search.status_filters.emplace(filter.status, checked.contains(filter.status) == filter.option);
    }
    if (search.gem) return search;
    if (checked.contains(ItemStatus::unidentified) && !draft.statuses.contains(ItemStatus::unidentified)) return search;
    const auto& selected = member(params, "stats");
    if (!selected.is_array() || selected.size() > draft.modifiers.size()) throw std::runtime_error("词缀选项无效。");
    for (const auto& row : selected) add_selected_modifier(search, draft, row);
    return search;
}

TradeStatCatalog::TradeStatCatalog(TradeRequest request) : request_(std::move(request)) {}

void TradeStatCatalog::refresh(std::stop_token stop) {
    using namespace std::chrono;
    if (steady_clock::now() < refresh_at_) return;
    constexpr auto catalog_limit = 8 * 1024 * 1024;
    const auto response = request_("/api/trade/data/stats", {}, {}, stop, catalog_limit);
    wait_for(stop, 0);
    std::vector<Entry> updated;
    if (response.status == 200) {
        const auto catalog = Json::parse(response.body, nullptr, false);
        const auto& groups = member(catalog, "result");
        if (groups.is_array()) for (const auto& group : groups) {
            const auto category = text(group, "id");
            const auto& entries = member(group, "entries");
            if (category.empty() || category == "pseudo" || !entries.is_array()) continue;
            for (const auto& entry : entries) {
                const auto id = text(entry, "id");
                auto format = normalize(text(entry, "text"));
                if (id.empty() || format.empty() || format == "#" || !member(entry, "option").is_null()) continue;
                updated.push_back({id, category, std::move(format)});
            }
        }
    }
    if (!updated.empty()) {
        entries_ = std::move(updated);
        refresh_at_ = steady_clock::now() + hours(1);
        warning_.clear();
    } else {
        refresh_at_ = steady_clock::now() + std::max(seconds(60), response.retry_after.value_or(seconds(0)));
        warning_ = entries_.empty() ? "词缀目录暂不可用，可按名称和稀有度查价。" : "词缀目录更新失败，正在使用上次的目录。";
    }
}

std::optional<TradeEffect> TradeStatCatalog::match(std::span<const TradeEffect> lines, std::stop_token stop) const {
    auto modifier = lines.front();
    for (const auto& line : lines.subspan(1)) {
        if (line.category != modifier.category) return std::nullopt;
        modifier.text += '\n' + line.text;
        modifier.match_text += '\n';
        modifier.match_text += line.match_text;
        modifier.has_roll_range = modifier.has_roll_range || line.has_roll_range;
        modifier.bounds_locked = modifier.bounds_locked || line.bounds_locked;
    }
    wait_for(stop, 0);
    if (auto direct = match_stat(modifier, false)) return direct;
    // The catalog can describe a negative roll using the positive stat's template.
    if (std::ranges::any_of(negative_stats, [&](const auto& pair) { return modifier.match_text.find(pair.second) != std::string::npos; })) {
        return match_stat(std::move(modifier), true);
    }
    return std::nullopt;
}

std::optional<TradeEffect> TradeStatCatalog::match_stat(TradeEffect modifier, bool allow_reduction) const {
    constexpr std::string_view local_marker = "(区域)";
    std::string_view matched_category;
    bool shared_minimum = true;
    bool has_exact_match = false;
    for (const auto& entry : entries_) {
        if (!modifier.category.empty() && entry.category != modifier.category) continue;
        auto rolls = match_format(entry.format, modifier.match_text, allow_reduction);
        if (!rolls) {
            if (has_exact_match || !entry.format.ends_with(local_marker)) continue;
            const auto unmarked = std::string_view(entry.format).substr(0, entry.format.size() - local_marker.size());
            rolls = match_format(unmarked, modifier.match_text, allow_reduction);
            if (!rolls) continue;
        } else if (!has_exact_match) {
            // The site adds the local marker to some labels. Prefer an exact match if it exists.
            has_exact_match = true;
            modifier.stat_ids.clear();
            shared_minimum = true;
        }
        const auto minimum = default_minimum(*rolls, entry.format);
        if (modifier.stat_ids.empty()) {
            modifier.minimum = minimum;
            matched_category = entry.category;
        } else {
            shared_minimum = shared_minimum && modifier.minimum == minimum;
            if (matched_category != entry.category) matched_category = {};
        }
        modifier.stat_ids.push_back(entry.id);
    }
    if (modifier.stat_ids.empty()) return std::nullopt;
    std::ranges::sort(modifier.stat_ids);
    const auto duplicates = std::ranges::unique(modifier.stat_ids);
    modifier.stat_ids.erase(duplicates.begin(), duplicates.end());
    if (!shared_minimum) modifier.minimum.reset();
    if (modifier.category.empty()) modifier.category = matched_category;
    return modifier;
}

std::pair<TradeEffect, std::size_t> TradeStatCatalog::resolve_effect(std::span<const TradeEffect> lines, std::stop_token stop) const {
    for (auto length = lines.size(); length > 0; --length) {
        if (auto matched = match(lines.first(length), stop)) return {std::move(*matched), length};
    }
    return {lines.front(), 1};
}

std::size_t TradeStatCatalog::resolve_modifier(std::span<TradeModifier> rows, std::stop_token stop) const {
    auto& first = rows.front();
    if (first.effects.size() > 1) {
        std::vector<TradeEffect> resolved;
        const std::span<const TradeEffect> effects = first.effects;
        for (std::size_t at = 0; at < effects.size();) {
            auto [effect, length] = resolve_effect(effects.subspan(at), stop);
            resolved.push_back(std::move(effect));
            at += length;
        }
        first.effects = std::move(resolved);
        return 1;
    }

    // Shared section headings group effects only when the catalog recognizes the combined text.
    std::vector<TradeEffect> lines{first.effects.front()};
    if (first.has_header) for (const auto& next : rows.subspan(1)) {
        if (next.group != first.group || next.effects.size() != 1 ||
            next.effects.front().category != lines.front().category) break;
        lines.push_back(next.effects.front());
    }
    auto [effect, length] = resolve_effect(lines, stop);
    first.effects.front() = std::move(effect);
    return length;
}

void TradeStatCatalog::resolve_fracture(TradeEffect& effect) const {
    const auto& source = effect.category;
    if (!source.empty() && source != "explicit" && source != "fractured" && source != "crafted") return;
    // 简略物品文本没有标题时，原始候选可能同时包含普通和破碎版本。
    if (source.empty()) {
        std::erase_if(effect.stat_ids, [&](const auto& id) {
            if (!id.starts_with("fractured.")) return false;
            effect.alternate_stat_ids.push_back(id);
            return true;
        });
        return;
    }
    // 同一官方词缀在两个分类中共用编号。只允许切换到目录中实际存在的条目。
    const std::string target = source == "fractured" ? "explicit" : "fractured";
    for (const auto& id : effect.stat_ids) {
        const auto separator = id.find('.');
        if (separator == id.npos) continue;
        const auto counterpart = target + id.substr(separator);
        const auto match = std::ranges::find(entries_, counterpart, &Entry::id);
        if (match != entries_.end() && match->category == target) effect.alternate_stat_ids.push_back(match->id);
    }
}

void TradeStatCatalog::resolve(TradeDraft& draft, std::stop_token stop) {
    if (draft.modifiers.empty()) return;
    refresh(stop);
    draft.catalog_warning = warning_;
    if (entries_.empty()) return;
    std::vector<TradeModifier> resolved;
    const std::span<TradeModifier> modifiers = draft.modifiers;
    for (std::size_t at = 0; at < draft.modifiers.size();) {
        const auto rows = modifiers.subspan(at);
        at += resolve_modifier(rows, stop);
        if (draft.rarity != "unique") {
            for (auto& effect : rows.front().effects) resolve_fracture(effect);
        }
        resolved.push_back(std::move(rows.front()));
    }
    draft.modifiers = std::move(resolved);
}

}
