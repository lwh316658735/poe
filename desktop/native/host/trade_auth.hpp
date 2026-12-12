#pragma once

#include "../config.hpp"

#include <filesystem>
#include <cstdint>
#include <future>
#include <thread>

namespace poe {

inline constexpr std::size_t trade_session_limit = 256;
enum class TradeCheck { valid, expired, rate_limited, network_error, unexpected_response };
TradeCheck classify_trade_response(unsigned status, std::string_view body);

struct TradeCredential {
    std::string value;
    bool has_browser_profile = false;
};

struct TradeSession { std::string value; std::uint64_t revision; };

struct TradeAuthAccess {
    std::function<std::optional<TradeCredential>()> read;
    std::function<void(const TradeCredential&)> save;
    std::function<void()> erase;
    std::function<TradeCheck(std::string_view, std::stop_token)> check;
};

class TradeAuth {
public:
    enum class Update { none, state, login_finished, restore_browser };
    explicit TradeAuth(TradeAuthAccess access);

    Json snapshot() const;
    Json get();
    bool begin_login();
    bool login_cookie(std::string_view value);
    bool cancel_login(std::string_view message = {});
    bool interactive_login() const;
    std::string_view browser_session() const;
    std::optional<TradeSession> current_session() const;
    Update reject_session(std::uint64_t revision, bool allow_recovery);
    void submit(std::string_view value);
    void verify();
    bool clear();
    void finish_clear(std::string_view message);
    Update poll();

private:
    enum class Source { saved, manual, login };
    enum class BrowserWork { idle, signing_in, restoring, clearing };
    enum class StartupRecovery { idle, running, failed };
    enum class Status { signed_out, unverified, valid, expired };
    void load();
    void require_idle() const;
    void start(std::string value, Source source);
    void finish(TradeCheck checked, Source source);
    bool recover_browser();
    void finish_startup_recovery(bool succeeded);

    TradeAuthAccess access_;
    std::optional<TradeCredential> saved_;
    std::string candidate_;
    std::string message_;
    Json clear_result_ = nullptr;
    std::future<TradeCheck> result_;
    std::jthread worker_;
    Source source_ = Source::saved;
    Status status_ = Status::signed_out;
    bool attempted_load_ = false;
    bool loaded_ = false;
    BrowserWork browser_work_ = BrowserWork::idle;
    StartupRecovery startup_recovery_ = StartupRecovery::idle;
    bool discard_result_ = false;
    std::uint64_t session_revision_ = 0;
};

TradeAuthAccess windows_trade_auth(const std::filesystem::path& app_profile);

}
