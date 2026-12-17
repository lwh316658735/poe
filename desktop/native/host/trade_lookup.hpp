#pragma once

#include "trade_auth.hpp"
#include "trade_market.hpp"

#include <mutex>
#include <variant>
#include <vector>

namespace poe {

enum class ItemLookupMode { trade, map_analysis };

struct MoreTradeListings {};
using TradeLookupRequest = std::variant<TradeSearch, MoreTradeListings>;

struct TradeLookupUpdate {
    Json state;
    bool complete = false;
    std::optional<std::uint64_t> rejected_session;
    std::optional<TradeLookupRequest> retry;
    std::optional<TradeDraft> draft;
};

class TradeLookup {
public:
    using Capture = std::function<std::string(std::stop_token)>;
    explicit TradeLookup(TradeRequest request);

    void capture(Capture copy, ItemLookupMode mode = ItemLookupMode::trade);
    TradeSearch prepare_search(std::string league, const Json& params) const;
    void search(TradeLookupRequest request, TradeSession session, bool can_recover = true);
    void report(std::string_view message, bool more);
    void cancel();
    bool busy() const { return busy_; }
    bool capturing() const { return busy_ && capturing_; }
    std::vector<TradeLookupUpdate> take_updates();

private:
    void start_worker(std::function<void(std::stop_token)> work, bool capturing, ItemLookupMode mode = ItemLookupMode::trade);
    void resolve_trade_item(std::string_view content, std::stop_token stop);
    void run_search(TradeLookupRequest request, const TradeSession& session, bool can_recover, std::stop_token stop);
    void publish(TradeLookupUpdate update);

    TradeMarket market_;
    TradeStatCatalog catalog_;
    TradeItemCatalog items_catalog_;
    std::mutex mutex_;
    std::vector<TradeLookupUpdate> updates_;
    std::optional<TradeLookupUpdate> ui_update_;
    std::optional<TradeDraft> draft_;
    std::uint64_t draft_id_ = 0;
    bool busy_ = false;
    bool capturing_ = false;
    bool discard_ = false;
    std::jthread worker_;
};

}
