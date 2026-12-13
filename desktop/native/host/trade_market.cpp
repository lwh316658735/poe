#include "trade_market.hpp"
#include "../task_execution.hpp"
#include "../trade_settings.hpp"

#include <algorithm>
#include <cmath>
#include <set>

namespace poe {
namespace {

constexpr auto catalog_lifetime = std::chrono::hours(1);
constexpr auto default_retry_delay = std::chrono::seconds(60);
constexpr std::size_t league_catalog_limit = 64 * 1024;
constexpr std::size_t search_limit = 512 * 1024;
constexpr std::size_t listings_limit = 2 * 1024 * 1024;
constexpr std::size_t listings_per_page = 10;
constexpr std::string_view digits = "0123456789";

std::string encode(std::string_view value) {
    constexpr char hex[] = "0123456789ABCDEF";
    std::string encoded;
    for (const unsigned char ch : value) {
        if ((ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') || (ch >= '0' && ch <= '9') ||
            ch == '-' || ch == '_' || ch == '.' || ch == '~') encoded += static_cast<char>(ch);
        else {
            encoded += '%';
            encoded += hex[ch >> 4];
            encoded += hex[ch & 15];
        }
    }
    return encoded;
}

bool is_regular_season(std::string_view name) {
    constexpr std::string_view suffix = "赛季";
    if (!name.starts_with('S') || !name.ends_with(suffix) || name.size() <= suffix.size() + 1) return false;
    name.remove_prefix(1);
    name.remove_suffix(suffix.size());
    return name.find_first_not_of(digits) == name.npos;
}

const Json& results(const Json& response) {
    const auto& entries = member(response, "result");
    if (!entries.is_array()) throw std::runtime_error("国服交易站返回了无法识别的结果。");
    return entries;
}

Json stat_condition(std::string_view id, const TradeStatFilter& stat) {
    Json entry{{"id", id}};
    if (stat.min) entry["value"]["min"] = *stat.min;
    if (stat.max) entry["value"]["max"] = *stat.max;
    return entry;
}

Json search_stat_groups(const TradeSearch& search) {
    auto groups = Json::array({{{"type", "and"}, {"filters", Json::array()}}});
    for (const auto& stat : search.stats) {
        if (stat.ids.size() == 1) {
            groups.front()["filters"].push_back(stat_condition(stat.ids.front(), stat));
            continue;
        }
        auto alternatives = Json::array();
        for (const auto& id : stat.ids) alternatives.push_back(stat_condition(id, stat));
        groups.push_back({{"type", "count"}, {"value", {{"min", 1}}}, {"filters", std::move(alternatives)}});
    }
    return groups;
}

Json item_query_option(std::string_view value, std::string_view discriminator) {
    if (discriminator.empty()) return value;
    return {{"option", value}, {"discriminator", discriminator}};
}

Json search_query(const TradeSearch& search) {
    Json query{
        {"status", {{"option", "any"}}},
        {"stats", search_stat_groups(search)},
        {"filters", Json::object()},
    };
    if (search.gem) {
        const auto& gem = *search.gem;
        query["type"] = item_query_option(gem.item_type.type, gem.item_type.discriminator);
        auto& filters = query["filters"]["misc_filters"]["filters"];
        if (gem.values.level) filters["gem_level"] = {{"min", *gem.values.level}, {"max", *gem.values.level}};
        filters["quality"] = {{"min", gem.values.quality}, {"max", gem.values.quality}};
    } else if (search.unique_name) {
        query["name"] = item_query_option(search.unique_name->name, search.unique_discriminator);
        query["type"] = item_query_option(search.unique_name->base_type, search.unique_discriminator);
    } else if (search.base_type) {
        query["type"] = *search.base_type;
    } else {
        query["term"] = search.item;
    }
    if (search.rarity) query["filters"]["type_filters"]["filters"]["rarity"]["option"] = *search.rarity;
    for (const auto& filter : trade_status_filters) {
        if (const auto value = search.status_filters.find(filter.status); value != search.status_filters.end()) {
            query["filters"]["misc_filters"]["filters"][filter.field]["option"] = value->second ? "true" : "false";
        }
    }
    return {{"query", std::move(query)}, {"sort", {{"price", "asc"}}}};
}

std::vector<std::string> listing_ids(const Json& response) {
    std::vector<std::string> ids;
    std::set<std::string_view> seen;
    for (const auto& id : results(response)) {
        if (!id.is_string()) throw std::runtime_error("国服交易站返回了无效的挂牌编号。");
        const auto& value = id.get_ref<const std::string&>();
        if (value.empty() || value.size() > 128) throw std::runtime_error("国服交易站返回了无效的挂牌编号。");
        if (seen.insert(value).second) ids.push_back(value);
    }
    return ids;
}

std::string listing_path(std::span<const std::string> ids, std::string_view query) {
    std::string path = "/api/trade/fetch/";
    for (const auto& id : ids) {
        if (&id != &ids.front()) path += ',';
        path += encode(id);
    }
    return path + "?query=" + encode(query);
}

void listing_modifiers(Json& details, const Json& item) {
    // 先读取单列的破碎词缀，再合并新版 ItemMod 对象上的逐条标记。
    constexpr std::array fields{"fracturedMods", "enchantMods", "implicitMods", "explicitMods",
        "craftedMods", "veiledMods", "runeMods", "crucibleMods"};
    for (const auto field : fields) {
        const auto& modifiers = member(item, field);
        if (!modifiers.is_array()) continue;
        // 旧格式只有整件物品的标记时，仅在唯一一条外延词缀上推断破碎。
        const bool single = std::string_view(field) == "explicitMods" && modifiers.size() == 1 &&
            flag(item, "fractured") && !details.contains("fracturedMods");
        for (const auto& modifier : modifiers) {
            auto line = modifier.is_string() ? modifier.get<std::string>() : text(modifier, "description");
            if (line.empty()) continue;
            const auto& flags = member(modifier, "flags");
            const bool fractured = flag(flags, "fractured", single && flags.empty());
            auto& lines = details[fractured ? "fracturedMods" : field];
            if (fractured && std::find(lines.begin(), lines.end(), line) != lines.end()) continue;
            lines.push_back(std::move(line));
        }
    }
}

Json listing_item(const Json& item) {
    Json details = Json::object();
    constexpr std::array fields{"name", "typeLine", "baseType", "rarity", "ilvl", "properties", "requirements",
        "sockets", "identified", "corrupted", "doubleCorrupted", "mirrored", "split", "fractured", "synthesised"};
    for (const auto field : fields) {
        const auto& value = member(item, field);
        if (!value.is_null()) details[field] = value;
    }
    listing_modifiers(details, item);
    return details;
}

Json listing_rows(const Json& response, std::span<const std::string> ids) {
    auto rows = Json::array();
    const auto& listings = results(response);
    for (const auto& id : ids) {
        const auto result = std::ranges::find_if(listings, [&](const auto& entry) { return text(entry, "id") == id; });
        if (result == listings.end()) continue;
        const auto& price = member(member(*result, "listing"), "price");
        const auto amount = number(price, "amount", -1);
        const auto currency = text(price, "currency");
        if (!std::isfinite(amount) || amount < 0 || currency.empty()) continue;
        rows.push_back({{"id", id}, {"amount", amount}, {"currency", currency},
            {"item", listing_item(member(*result, "item"))}});
    }
    return rows;
}

}

TradeMarket::TradeMarket(TradeRequest request) : request_(std::move(request)) {}

Json TradeMarket::read(std::string_view path, std::string_view body, std::string_view session, std::stop_token stop,
                       std::size_t limit, bool seasonal_search) {
    using namespace std::chrono;
    wait_for(stop, 0);
    const auto now = steady_clock::now();
    if (now < retry_at_) {
        throw std::runtime_error("交易站请求受限，请在 " + std::to_string(ceil<seconds>(retry_at_ - now).count()) + " 秒后重试。");
    }
    const auto response = request_(path, body, session, stop, limit);
    wait_for(stop, 0);
    if (!response.status) throw std::runtime_error("无法连接国服交易站，请检查网络后重试。");
    if (response.status == 401 && !session.empty()) throw TradeSessionExpired{};
    if (response.status == 429) {
        const auto delay = std::max(seconds(1), response.retry_after.value_or(default_retry_delay));
        retry_at_ = steady_clock::now() + delay;
        throw std::runtime_error("交易站请求受限，请在 " + std::to_string(delay.count()) + " 秒后重试。");
    }
    if (seasonal_search && (response.status == 400 || response.status == 404)) leagues_.expires = {};
    if (response.status == 404 && seasonal_search) {
        throw std::runtime_error("当前赛季可能已变化，请重新查价。");
    }
    if (response.status != 200) throw std::runtime_error("国服交易站暂时无法完成查询，请稍后重试。");
    auto parsed = Json::parse(response.body, nullptr, false);
    if (!parsed.is_object()) throw std::runtime_error("国服交易站返回了无法识别的结果。");
    return parsed;
}

std::string TradeMarket::league(std::string_view setting, std::stop_token stop) {
    if (setting == permanent_trade_league) return "永久";
    if (setting != seasonal_trade_league) throw std::runtime_error("请重新选择有效的查价区服。");
    const auto now = std::chrono::steady_clock::now();
    if (now >= leagues_.expires) {
        leagues_.entries = results(read("/api/trade/data/leagues", {}, {}, stop, league_catalog_limit));
        leagues_.expires = now + catalog_lifetime;
    }
    std::set<std::string> seasons;
    for (const auto& entry : leagues_.entries) {
        auto name = text(entry, "id");
        if (text(entry, "realm") == "pc" && is_regular_season(name)) seasons.insert(std::move(name));
    }
    if (seasons.size() == 1) return *seasons.begin();
    leagues_.expires = {};
    throw std::runtime_error("无法确认当前普通赛季，请稍后重试。");
}

Json TradeMarket::search(const TradeSearch& search, std::string_view session, std::stop_token stop) {
    search_results_.reset();
    if (search.item.empty()) throw std::runtime_error("未读取到可查价的物品名称。");
    const auto selected = league(search.league, stop);
    const auto search_result = read("/api/trade/search/" + encode(selected), search_query(search).dump(), session,
        stop, search_limit, search.league == seasonal_trade_league);
    const auto& total = member(search_result, "total");
    if (!total.is_number_integer() || total < 0) throw std::runtime_error("国服交易站返回了无效的挂牌数量。");
    SearchResults result{text(search_result, "id"), listing_ids(search_result),
        {{"item", search.item}, {"league", selected}, {"total", total}, {"rows", Json::array()}}};
    // 国服返回压缩后的查询条件，编号长度随筛选条件变化。
    if (!result.ids.empty() && result.query.empty()) throw std::runtime_error("国服交易站未返回有效的查询编号。");
    append_page(result, session, stop);
    search_results_ = std::move(result);
    return search_results_->view;
}

Json TradeMarket::more(std::string_view session, std::stop_token stop) {
    if (!search_results_) throw std::runtime_error("查价结果已失效，请重新查询。");
    append_page(*search_results_, session, stop);
    return search_results_->view;
}

void TradeMarket::append_page(SearchResults& result, std::string_view session, std::stop_token stop) {
    const auto count = std::min(listings_per_page, result.ids.size() - result.next);
    if (count) {
        const auto page = std::span<const std::string>(result.ids).subspan(result.next, count);
        auto rows = listing_rows(read(listing_path(page, result.query), {}, session, stop, listings_limit), page);
        auto& loaded = result.view["rows"];
        for (auto& row : rows) loaded.push_back(std::move(row));
        result.next += count;
    }
    result.view["hasMore"] = result.next < result.ids.size();
}

}
