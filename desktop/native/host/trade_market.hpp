#pragma once

#include "trade_item.hpp"

#include <vector>

namespace poe {

class TradeSessionExpired : public std::runtime_error {
public:
    TradeSessionExpired() : std::runtime_error("交易站登录已失效，请重新登录后查价。") {}
};

class TradeMarket {
public:
    explicit TradeMarket(TradeRequest request);
    Json search(const TradeSearch& search, std::string_view session, std::stop_token stop);
    Json more(std::string_view session, std::stop_token stop);

private:
    struct Catalog { Json entries; std::chrono::steady_clock::time_point expires; };
    struct SearchResults {
        std::string query;
        std::vector<std::string> ids;
        Json view;
        std::size_t next = 0;
    };
    std::string league(std::string_view setting, std::stop_token stop);
    void append_page(SearchResults& results, std::string_view session, std::stop_token stop);
    Json read(std::string_view path, std::string_view body, std::string_view session, std::stop_token stop,
        std::size_t limit, bool seasonal_search = false);

    TradeRequest request_;
    Catalog leagues_{};
    std::optional<SearchResults> search_results_;
    std::chrono::steady_clock::time_point retry_at_{};
};

}
