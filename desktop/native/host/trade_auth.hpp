#pragma once

#include "../config.hpp"

#include <future>
#include <thread>

namespace poe {

inline constexpr std::size_t trade_session_limit = 256;
enum class TradeCheck { valid, expired, rate_limited, network_error, unexpected_response };
TradeCheck classify_trade_response(unsigned status, std::string_view body);

struct TradeAuthAccess {
    std::function<std::optional<std::string>()> read;
    std::function<void(std::string_view)> save;
    std::function<void()> erase;
    std::function<TradeCheck(std::string_view, std::stop_token)> check;
};

class TradeAuth {
public:
    enum class Update { none, state, login_finished };
    explicit TradeAuth(TradeAuthAccess access);

    Json snapshot() const;
    Json get();
    void begin_login();
    bool login_cookie(std::string_view value);
    void cancel_login(std::string_view message = {});
    void submit(std::string_view value);
    void verify();
    void clear();
    Update poll();

private:
    enum class Source { saved, manual, login };
    enum class Status { signed_out, unverified, valid, expired };
    void load();
    void require_idle() const;
    void start(std::string value, Source source);
    void finish(TradeCheck checked, Source source);

    TradeAuthAccess access_;
    std::optional<std::string> saved_;
    std::string candidate_;
    std::string message_;
    std::future<TradeCheck> result_;
    std::jthread worker_;
    Source source_ = Source::saved;
    Status status_ = Status::signed_out;
    bool attempted_load_ = false;
    bool loaded_ = false;
    bool login_open_ = false;
    bool discard_result_ = false;
};

TradeAuthAccess windows_trade_auth();

}
