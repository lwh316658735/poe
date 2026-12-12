#include "trade_auth.hpp"

#include <chrono>

namespace poe {
namespace {

constexpr std::string_view cookie_prefix = "POESESSID=";
constexpr std::string_view whitespace = " \t\r\n";
constexpr std::string_view session_characters =
    "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_-";

std::string_view session_value(std::string_view value) {
    const auto first = value.find_first_not_of(whitespace);
    if (first == value.npos) return {};
    value = value.substr(first, value.find_last_not_of(whitespace) - first + 1);
    if (value.starts_with(cookie_prefix)) value.remove_prefix(cookie_prefix.size());
    if (value.size() > trade_session_limit || value.find_first_not_of(session_characters) != value.npos) return {};
    return value;
}

const char* check_message(TradeCheck check) {
    switch (check) {
    case TradeCheck::expired: return "会话无效或已过期，请重新登录或填写新的 POESESSID。";
    case TradeCheck::rate_limited: return "国服交易站限制了验证频率，请稍后重试。";
    case TradeCheck::network_error: return "无法连接国服交易站，请检查网络后重试。";
    case TradeCheck::unexpected_response: return "国服交易站返回异常，暂时无法验证登录。";
    case TradeCheck::valid: return "";
    }
    return "暂时无法验证登录。";
}

}

TradeCheck classify_trade_response(unsigned status, std::string_view body) {
    if (status == 401) return TradeCheck::expired;
    if (status == 429) return TradeCheck::rate_limited;
    if (status != 200) return TradeCheck::unexpected_response;
    const auto response = Json::parse(body, nullptr, false);
    return response.is_object() && response.contains("result") && response.at("result").is_array()
        ? TradeCheck::valid : TradeCheck::unexpected_response;
}

TradeAuth::TradeAuth(TradeAuthAccess access) : access_(std::move(access)) {}

Json TradeAuth::snapshot() const {
    auto status = "signedOut";
    switch (status_) {
    case Status::signed_out: break;
    case Status::unverified: status = "unverified"; break;
    case Status::valid: status = "valid"; break;
    case Status::expired: status = "expired"; break;
    }
    auto pending = result_.valid() ? "verifying" : "idle";
    if (browser_work_ == BrowserWork::clearing) pending = "clearing";
    else if (browser_work_ == BrowserWork::restoring) pending = "restoring";
    else if (browser_work_ == BrowserWork::signing_in && !result_.valid()) pending = "signingIn";
    return {{"status", status}, {"pending", pending}, {"message", message_}, {"clearResult", clear_result_},
        {"canVerify", saved_.has_value() || !loaded_}, {"canClear", browser_work_ != BrowserWork::clearing},
        {"startupRecoveryFailed", startup_recovery_ == StartupRecovery::failed}};
}

Json TradeAuth::get() {
    if (!attempted_load_) {
        load();
        if (!loaded_) startup_recovery_ = StartupRecovery::failed;
        else if (saved_) {
            startup_recovery_ = StartupRecovery::running;
            try { start(saved_->value, Source::saved); }
            catch (...) {
                finish_startup_recovery(false);
                message_ = "无法启动登录验证，请重试。";
            }
        }
    }
    return snapshot();
}

void TradeAuth::load() {
    attempted_load_ = true;
    try {
        auto value = access_.read();
        if (value && (value->value.empty() || session_value(value->value) != value->value)) {
            throw std::runtime_error("Windows 凭据格式无效");
        }
        saved_ = std::move(value);
        loaded_ = true;
        if (saved_) status_ = Status::unverified;
    } catch (...) {
        message_ = "无法读取 Windows 中保存的登录。";
    }
}

void TradeAuth::require_idle() const {
    if (browser_work_ != BrowserWork::idle || result_.valid()) throw std::runtime_error("请先完成或取消当前登录操作。");
}

bool TradeAuth::begin_login() {
    require_idle();
    clear_result_ = nullptr;
    browser_work_ = BrowserWork::signing_in;
    message_.clear();
    return status_ == Status::valid || !saved_ || !saved_->has_browser_profile;
}

bool TradeAuth::login_cookie(std::string_view value) {
    if ((browser_work_ != BrowserWork::signing_in && browser_work_ != BrowserWork::restoring) || result_.valid()) return false;
    value = session_value(value);
    if (value.empty()) {
        cancel_login("官网登录未返回有效的 POESESSID，请重试或手动填写。");
        return false;
    }
    start(std::string(value), Source::login);
    return true;
}

bool TradeAuth::cancel_login(std::string_view message) {
    if (browser_work_ != BrowserWork::signing_in && browser_work_ != BrowserWork::restoring) return false;
    if (browser_work_ == BrowserWork::restoring && message.empty()) message = check_message(TradeCheck::expired);
    browser_work_ = BrowserWork::idle;
    if (result_.valid() && source_ == Source::login) {
        discard_result_ = true;
        candidate_.clear();
        worker_.request_stop();
    }
    message_ = message;
    finish_startup_recovery(false);
    return true;
}

bool TradeAuth::interactive_login() const { return browser_work_ == BrowserWork::signing_in; }

std::string_view TradeAuth::browser_session() const {
    if (saved_ && saved_->has_browser_profile && status_ == Status::expired &&
        (browser_work_ == BrowserWork::restoring || browser_work_ == BrowserWork::signing_in)) return saved_->value;
    return {};
}

std::optional<TradeSession> TradeAuth::current_session() const {
    if (!saved_ || status_ != Status::valid || browser_work_ != BrowserWork::idle || result_.valid()) return std::nullopt;
    return TradeSession{saved_->value, session_revision_};
}

TradeAuth::Update TradeAuth::reject_session(std::uint64_t revision, bool allow_recovery) {
    if (revision != session_revision_ || status_ != Status::valid) return Update::none;
    ++session_revision_;
    status_ = Status::expired;
    message_ = check_message(TradeCheck::expired);
    return allow_recovery && recover_browser() ? Update::restore_browser : Update::state;
}

void TradeAuth::submit(std::string_view value) {
    require_idle();
    clear_result_ = nullptr;
    value = session_value(value);
    if (value.empty()) throw std::runtime_error("请输入有效的 POESESSID 会话值。");
    start(std::string(value), Source::manual);
}

void TradeAuth::verify() {
    require_idle();
    clear_result_ = nullptr;
    message_.clear();
    if (!loaded_) load();
    if (saved_) start(saved_->value, Source::saved);
    else if (loaded_) finish_startup_recovery(true);
}

bool TradeAuth::clear() {
    if (browser_work_ == BrowserWork::clearing) throw std::runtime_error("正在清除本地登录，请稍后重试。");
    attempted_load_ = true;
    if (startup_recovery_ == StartupRecovery::running) startup_recovery_ = StartupRecovery::idle;
    browser_work_ = BrowserWork::idle;
    discard_result_ = result_.valid();
    candidate_.clear();
    worker_.request_stop();
    try {
        access_.erase();
        loaded_ = true;
        saved_.reset();
        ++session_revision_;
        status_ = Status::signed_out;
        finish_startup_recovery(true);
        message_.clear();
        clear_result_ = {{"credential", "cleared"}, {"profile", "pending"}};
        browser_work_ = BrowserWork::clearing;
        return true;
    } catch (...) {
        clear_result_ = {{"credential", "failed"}, {"profile", "skipped"}};
        message_ = "无法清除 Windows 中保存的登录，请重试。";
        return false;
    }
}

void TradeAuth::finish_clear(std::string_view message) {
    if (browser_work_ != BrowserWork::clearing) return;
    clear_result_["profile"] = message.empty() ? "cleared" : "failed";
    browser_work_ = BrowserWork::idle;
    message_ = message;
}

void TradeAuth::start(std::string value, Source source) {
    std::promise<TradeCheck> promise;
    auto result = promise.get_future();
    worker_ = std::jthread([check = access_.check, session = value, promise = std::move(promise)](std::stop_token stop) mutable {
        try { promise.set_value(check(session, stop)); }
        catch (...) { promise.set_value(TradeCheck::network_error); }
    });
    result_ = std::move(result);
    candidate_ = std::move(value);
    source_ = source;
    discard_result_ = false;
    message_.clear();
}

TradeAuth::Update TradeAuth::poll() {
    if (!result_.valid() || result_.wait_for(std::chrono::seconds(0)) != std::future_status::ready) return Update::none;
    const auto checked = result_.get();
    if (discard_result_) return Update::state;
    browser_work_ = BrowserWork::idle;
    finish(checked, source_);
    candidate_.clear();
    if (source_ == Source::saved && checked == TradeCheck::expired && recover_browser()) {
        return Update::restore_browser;
    }
    finish_startup_recovery(status_ == Status::valid);
    return source_ == Source::login ? Update::login_finished : Update::state;
}

bool TradeAuth::recover_browser() {
    if (!saved_ || !saved_->has_browser_profile || browser_work_ != BrowserWork::idle || result_.valid()) return false;
    browser_work_ = BrowserWork::restoring;
    message_.clear();
    return true;
}

void TradeAuth::finish_startup_recovery(bool succeeded) {
    if (succeeded) startup_recovery_ = StartupRecovery::idle;
    else if (startup_recovery_ == StartupRecovery::running) startup_recovery_ = StartupRecovery::failed;
}

void TradeAuth::finish(TradeCheck checked, Source source) {
    message_ = check_message(checked);
    if (checked != TradeCheck::valid) {
        if (source == Source::saved) status_ = checked == TradeCheck::expired ? Status::expired : Status::unverified;
        else if (!saved_ && checked == TradeCheck::expired) status_ = Status::expired;
        return;
    }
    if (source != Source::saved) {
        TradeCredential credential{std::move(candidate_), source == Source::login};
        try { access_.save(credential); }
        catch (...) { message_ = "会话验证成功，但 Windows 未能保存登录，请重试。"; return; }
        saved_ = std::move(credential);
        ++session_revision_;
        loaded_ = true;
    }
    status_ = Status::valid;
}

}
