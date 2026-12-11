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
    const auto pending = result_.valid() ? "verifying" : login_open_ ? "signingIn" : "idle";
    return {{"status", status}, {"pending", pending}, {"message", message_},
        {"canVerify", saved_.has_value() || !loaded_},
        {"canClear", saved_.has_value() || !loaded_ || login_open_ || (result_.valid() && !discard_result_)}};
}

Json TradeAuth::get() {
    if (!attempted_load_) {
        load();
        if (saved_) start(*saved_, Source::saved);
    }
    return snapshot();
}

void TradeAuth::load() {
    attempted_load_ = true;
    try {
        auto value = access_.read();
        if (value && (value->empty() || session_value(*value) != *value)) throw std::runtime_error("Windows 凭据格式无效");
        saved_ = std::move(value);
        loaded_ = true;
        if (saved_) status_ = Status::unverified;
    } catch (...) {
        message_ = "无法读取 Windows 中保存的登录。";
    }
}

void TradeAuth::require_idle() const {
    if (login_open_ || result_.valid()) throw std::runtime_error("请先完成或取消当前登录验证。");
}

void TradeAuth::begin_login() {
    require_idle();
    login_open_ = true;
    message_.clear();
}

bool TradeAuth::login_cookie(std::string_view value) {
    if (!login_open_ || result_.valid()) return false;
    value = session_value(value);
    if (value.empty()) {
        cancel_login("官网登录未返回有效的 POESESSID，请重试或手动填写。");
        return false;
    }
    start(std::string(value), Source::login);
    return true;
}

void TradeAuth::cancel_login(std::string_view message) {
    if (!login_open_) return;
    login_open_ = false;
    if (result_.valid() && source_ == Source::login) {
        discard_result_ = true;
        candidate_.clear();
        worker_.request_stop();
    }
    message_ = message;
}

void TradeAuth::submit(std::string_view value) {
    require_idle();
    value = session_value(value);
    if (value.empty()) throw std::runtime_error("请输入有效的 POESESSID 会话值。");
    start(std::string(value), Source::manual);
}

void TradeAuth::verify() {
    require_idle();
    message_.clear();
    if (!loaded_) load();
    if (saved_) start(*saved_, Source::saved);
}

void TradeAuth::clear() {
    attempted_load_ = true;
    login_open_ = false;
    discard_result_ = result_.valid();
    candidate_.clear();
    worker_.request_stop();
    try {
        access_.erase();
        loaded_ = true;
        saved_.reset();
        status_ = Status::signed_out;
        message_.clear();
    } catch (...) {
        message_ = "无法清除 Windows 中保存的登录，请重试。";
    }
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
    login_open_ = false;
    finish(checked, source_);
    candidate_.clear();
    return source_ == Source::login ? Update::login_finished : Update::state;
}

void TradeAuth::finish(TradeCheck checked, Source source) {
    message_ = check_message(checked);
    if (checked != TradeCheck::valid) {
        if (source == Source::saved) status_ = checked == TradeCheck::expired ? Status::expired : Status::unverified;
        else if (!saved_ && checked == TradeCheck::expired) status_ = Status::expired;
        return;
    }
    if (source != Source::saved) {
        try { access_.save(candidate_); }
        catch (...) { message_ = "会话验证成功，但 Windows 未能保存登录，请重试。"; return; }
        saved_ = std::move(candidate_);
        loaded_ = true;
    }
    status_ = Status::valid;
}

}
