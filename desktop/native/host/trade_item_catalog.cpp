#include "trade_item.hpp"
#include "../task_execution.hpp"

#include <algorithm>

namespace poe {
namespace {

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
    decltype(gems_) gems;
    if (response.status == 200) {
        const auto catalog = Json::parse(response.body, nullptr, false);
        const auto& groups = member(catalog, "result");
        if (groups.is_array()) for (const auto& group : groups) {
            const auto& entries = member(group, "entries");
            if (!entries.is_array()) continue;
            const bool gem_group = text(group, "id") == "gem";
            for (const auto& entry : entries) {
                const auto type = text(entry, "type");
                if (type.empty()) continue;
                if (gem_group) {
                    gems.push_back({type, text(entry, "text", type), text(entry, "disc")});
                } else if (member(member(entry, "flags"), "unique") == true) {
                    auto label = text(entry, "text");
                    auto name = text(entry, "name");
                    if (name.empty() || label.empty()) continue;
                    auto& options = bases[type];
                    if (std::ranges::find(options, label, &TradeUniqueOption::label) == options.end()) {
                        options.push_back({std::move(name), std::move(label), text(entry, "disc")});
                    }
                }
            }
        }
    }
    if (bases.empty() && gems.empty()) {
        refresh_at_ = steady_clock::now() + std::max(seconds(60), response.retry_after.value_or(seconds(0)));
        return;
    }
    bases_ = std::move(bases);
    gems_ = std::move(gems);
    refresh_at_ = steady_clock::now() + hours(1);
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
    if (draft.unique_names) {
        auto& names = *draft.unique_names;
        names.unavailable = bases_.empty();
        const auto options = bases_.find(names.base_type);
        if (options != bases_.end()) names.options = options->second;
    }
    if (draft.gem) resolve_gem(draft);
}

}
