#include "trade_item.hpp"
#include "../task_execution.hpp"

#include <algorithm>

namespace poe {
namespace {

bool equipment_group(std::string_view id) {
    constexpr std::array groups{"accessory", "armour", "flask", "jewel", "weapon", "heistequipment",
        "sanctum", "sentinel", "tincture", "idol", "graft", "enshrouded"};
    return std::ranges::find(groups, id) != groups.end();
}

void add_unique_option(std::map<std::string, std::vector<TradeUniqueOption>>& bases, const std::string& type, const Json& entry) {
    auto label = text(entry, "text");
    auto name = text(entry, "name");
    if (name.empty() || label.empty()) return;
    auto& options = bases[type];
    if (std::ranges::find(options, label, &TradeUniqueOption::label) == options.end()) {
        options.push_back({std::move(name), std::move(label), text(entry, "disc")});
    }
}

std::string gem_label_key(std::string_view label) {
    std::string key(label);
    constexpr std::array punctuation{std::pair{"（", "("}, std::pair{"）", ")"}, std::pair{"：", ":"}};
    for (const auto& [full, ascii] : punctuation) {
        for (auto at = key.find(full); at != key.npos; at = key.find(full, at + 1)) {
            key.replace(at, std::string_view(full).size(), ascii);
        }
    }
    std::erase_if(key, [](char ch) { return ch == ' ' || ch == '\t'; });
    return key;
}

}

std::optional<std::string_view> vaal_gem_base_type(std::string_view name) {
    for (const auto prefix : {std::string_view{"瓦尔："}, std::string_view{"瓦尔:"}, std::string_view{"Vaal "}}) {
        if (!name.starts_with(prefix)) continue;
        name.remove_prefix(prefix.size());
        const auto first = name.find_first_not_of(" \t");
        if (first != name.npos) return name.substr(first);
        break;
    }
    return std::nullopt;
}

TradeItemCatalog::TradeItemCatalog(TradeRequest request) : request_(std::move(request)) {}

void TradeItemCatalog::refresh(std::stop_token stop) {
    using namespace std::chrono;
    if (steady_clock::now() < refresh_at_) return;
    constexpr std::size_t items_limit = 2 * 1024 * 1024;
    const auto response = request_("/api/trade/data/items", {}, {}, stop, items_limit);
    wait_for(stop, 0);
    decltype(bases_) bases;
    decltype(equipment_types_) equipment;
    decltype(gems_) gems;
    if (response.status == 200) {
        const auto catalog = Json::parse(response.body, nullptr, false);
        const auto& groups = member(catalog, "result");
        if (groups.is_array()) for (const auto& group : groups) {
            const auto& entries = member(group, "entries");
            if (!entries.is_array()) continue;
            const auto id = text(group, "id");
            const bool is_equipment = equipment_group(id);
            for (const auto& entry : entries) {
                const auto type = text(entry, "type");
                if (type.empty()) continue;
                if (id == "gem") {
                    gems.push_back({type, text(entry, "text", type), text(entry, "disc")});
                } else if (member(member(entry, "flags"), "unique") == true) {
                    add_unique_option(bases, type, entry);
                } else if (is_equipment && text(entry, "name").empty() && text(entry, "disc").empty()) {
                    equipment.push_back(type);
                }
            }
        }
    }
    if (bases.empty() && gems.empty() && equipment.empty()) {
        refresh_at_ = steady_clock::now() + std::max(seconds(60), response.retry_after.value_or(seconds(0)));
        return;
    }
    bases_ = std::move(bases);
    equipment_types_ = std::move(equipment);
    gems_ = std::move(gems);
    refresh_at_ = steady_clock::now() + hours(1);
}

void TradeItemCatalog::resolve_base(TradeDraft& draft) const {
    std::string_view best;
    bool ambiguous = false;
    for (const auto& type : equipment_types_) {
        if (type.size() < best.size() || draft.item.find(type) == draft.item.npos) continue;
        // 类别本身也可能是目录条目，不能仅凭“戒指”二字截短一个未知底材。
        if (type == draft.item_class && type != draft.item) continue;
        if (type.size() > best.size()) {
            best = type;
            ambiguous = false;
        } else if (type != best) {
            ambiguous = true;
        }
    }
    if (!best.empty() && !ambiguous) {
        draft.item = best;
        draft.name_match = TradeNameMatch::base_type;
        return;
    }
    draft.name_match = TradeNameMatch::term;
    draft.catalog_warning += equipment_types_.empty() ? "物品目录暂不可用，已保留原名称搜索。" :
        "未能确认装备底材，已保留原名称搜索。";
}

void TradeItemCatalog::resolve_gem(TradeDraft& draft) const {
    auto& gem = *draft.gem;
    const auto label = gem.vaal_type ? gem.vaal_type->label : gem.normal.label;
    const auto key = gem_label_key(label);
    const auto selected = std::ranges::find_if(gems_, [&](const auto& type) { return gem_label_key(type.label) == key; });
    if (selected == gems_.end()) return;

    const auto base = vaal_gem_base_type(selected->type).value_or(selected->type);
    for (const auto& type : gems_) {
        if (type.discriminator != selected->discriminator) continue;
        if (type.type == base) gem.normal = type;
        if (draft.kind == TradeItemKind::skill_gem && vaal_gem_base_type(type.type) == base) gem.vaal_type = type;
    }
}

void TradeItemCatalog::resolve(TradeDraft& draft, std::stop_token stop) {
    refresh(stop);
    if (draft.name_match == TradeNameMatch::needs_catalog) resolve_base(draft);
    if (draft.unique_names) {
        auto& names = *draft.unique_names;
        names.unavailable = bases_.empty();
        const auto options = bases_.find(names.base_type);
        if (options != bases_.end()) names.options = options->second;
    }
    if (draft.gem) resolve_gem(draft);
}

}
