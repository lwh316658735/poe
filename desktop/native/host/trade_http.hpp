#pragma once

#include <chrono>
#include <functional>
#include <optional>
#include <stop_token>
#include <string>
#include <string_view>

namespace poe {

struct TradeHttpResponse {
    unsigned status = 0;
    std::string body;
    std::optional<std::chrono::seconds> retry_after;
};

using TradeRequest = std::function<TradeHttpResponse(std::string_view path, std::string_view body,
    std::string_view session, std::stop_token stop, std::size_t body_limit)>;

// An empty body makes a GET request. The destination is always the official trade host.
TradeHttpResponse request_trade(std::string_view path, std::string_view body,
    std::string_view session, std::stop_token stop, std::size_t body_limit);

}
