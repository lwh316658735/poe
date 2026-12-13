#pragma once

#include "trade_http.hpp"
#include "../items.hpp"

#include <array>
#include <set>
#include <span>

namespace poe {

struct TradeEffect {
    std::string text;
    std::string match_text;
    std::string category;
    std::vector<std::string> stat_ids;
    std::optional<double> minimum;
    bool bounds_locked = false;
    bool has_roll_range = false;
    std::vector<std::string> alternate_stat_ids{};
};

struct TradeModifier {
    std::vector<TradeEffect> effects;
    std::size_t group = 0;
    bool has_header = false;
    std::optional<AffixKind> affix_kind;
    std::string text() const;
    bool fractured() const;
    bool can_toggle_fracture() const;
};

enum class TradeItemKind { standard, map, skill_gem, support_gem, unavailable };
enum class TradeNameMatch { term, base_type, needs_catalog };

struct TradeStatusFilter {
    ItemStatus status;
    std::string_view field;
    std::string_view label;
    bool option;
};

inline constexpr std::array trade_status_filters{
    TradeStatusFilter{ItemStatus::mirrored, "mirrored", "已复制", true},
    TradeStatusFilter{ItemStatus::corrupted, "corrupted", "已腐化", true},
    TradeStatusFilter{ItemStatus::twice_corrupted, "twice_corrupted", "二次腐化", true},
    TradeStatusFilter{ItemStatus::split, "split", "分裂", true},
    TradeStatusFilter{ItemStatus::unidentified, "identified", "未鉴定", false},
    TradeStatusFilter{ItemStatus::synthesised, "synthesised_item", "忆境", true},
};

struct TradeUniqueOption {
    std::string name;
    std::string label;
    std::string discriminator;
};

struct TradeUniqueNames {
    std::string base_type;
    std::vector<TradeUniqueOption> options{};
    bool unavailable = false;
};

struct TradeGemType {
    std::string type, label, discriminator;
};

struct TradeGemValues {
    std::optional<int> level;
    int quality = 0;
};

struct TradeGem {
    TradeGemValues values;
    TradeGemType normal;
    std::optional<TradeGemType> vaal_type;
    bool vaal = false;
};

struct TradeGemSearch {
    TradeGemValues values;
    TradeGemType item_type;
    bool vaal = false;
};

struct TradeDraft {
    std::string item;
    std::optional<std::string> rarity;
    std::string rarity_label;
    std::vector<TradeModifier> modifiers;
    std::string catalog_warning;
    TradeItemKind kind = TradeItemKind::standard;
    std::set<ItemStatus> statuses{};
    std::optional<UniqueItemName> unique_name{};
    std::optional<TradeUniqueNames> unique_names{};
    std::optional<TradeGem> gem{};
    TradeNameMatch name_match = TradeNameMatch::term;
    std::string item_class{};
};

struct TradeStatFilter {
    std::vector<std::string> ids;
    std::optional<double> min;
    std::optional<double> max;
};

struct TradeSearch {
    std::string league;
    std::string item;
    std::optional<std::string> rarity;
    std::vector<TradeStatFilter> stats;
    std::map<ItemStatus, bool> status_filters{};
    std::optional<UniqueItemName> unique_name{};
    std::optional<std::string> base_type{};
    std::string unique_discriminator{};
    std::optional<TradeGemSearch> gem{};
};

std::optional<std::string_view> vaal_gem_base_type(std::string_view name);
TradeDraft read_trade_item(std::string_view clipboard);
Json trade_draft_state(const TradeDraft& draft, std::string_view id);
TradeSearch prepare_trade_search(const TradeDraft& draft, std::string league, const Json& params);

class TradeItemCatalog {
public:
    explicit TradeItemCatalog(TradeRequest request);
    void resolve(TradeDraft& draft, std::stop_token stop);

private:
    void refresh(std::stop_token stop);
    void resolve_gem(TradeDraft& draft) const;
    void resolve_base(TradeDraft& draft) const;
    TradeRequest request_;
    std::map<std::string, std::vector<TradeUniqueOption>> bases_;
    std::vector<std::string> equipment_types_;
    std::vector<TradeGemType> gems_;
    std::chrono::steady_clock::time_point refresh_at_{};
};

class TradeStatCatalog {
public:
    explicit TradeStatCatalog(TradeRequest request);
    void resolve(TradeDraft& draft, std::stop_token stop);

private:
    struct Entry { std::string id, category, format; };
    void refresh(std::stop_token stop);
    std::size_t resolve_modifier(std::span<TradeModifier> rows, std::stop_token stop) const;
    std::pair<TradeEffect, std::size_t> resolve_effect(std::span<const TradeEffect> lines, std::stop_token stop) const;
    std::optional<TradeEffect> match(std::span<const TradeEffect> lines, std::stop_token stop) const;
    std::optional<TradeEffect> match_stat(TradeEffect effect, bool allow_reduction) const;
    void resolve_fracture(TradeEffect& effect) const;

    TradeRequest request_;
    std::vector<Entry> entries_;
    std::chrono::steady_clock::time_point refresh_at_{};
    std::string warning_;
};

}
