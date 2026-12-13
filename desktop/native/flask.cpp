#include "flask.hpp"

#include <algorithm>
#include <limits>

namespace poe::flask {
namespace {

constexpr int confirmations = 2;
constexpr int default_cooldown = 2000;
constexpr int default_interval = 100;
constexpr int max_value = std::numeric_limits<int>::max();

std::optional<int> threshold(const Json& data, const std::string& key, int maximum) {
    const auto& value = data.at(key);
    if (value.is_null()) return {};
    if (!value.is_number_integer() || value < 0 || value > maximum) {
        throw std::runtime_error("药剂阈值须为 0 到 " + std::to_string(maximum) + " 的整数，或留空");
    }
    return value.get<int>();
}

Milliseconds duration(const Json& value, int low, int high, std::string_view name) {
    if (!value.is_number_integer() || value < low || value > high) {
        throw std::runtime_error(std::string(name) + "须为 " + std::to_string(low) + " 到 " +
                                 std::to_string(high) + " 毫秒的整数");
    }
    return Milliseconds(value.get<int>());
}

Rule rule(const Json& data, const std::string& prefix) {
    const auto key = text(data, prefix + "key");
    if (!valid_key(key)) throw std::runtime_error("药剂按键只能选择 1–5");
    return {key, threshold(data, prefix + "percent", 100), threshold(data, prefix + "value", max_value),
            duration(data.at(prefix + "cooldown_ms"), 100, 600000, "药剂冷却时间")};
}

bool valid(const std::optional<ocr::Reading>& reading) {
    if (!reading || !reading->value || *reading->value < 0) return false;
    return !reading->maximum || (*reading->maximum > 0 && *reading->value <= *reading->maximum);
}

bool meets(const Rule& rule, const ocr::Reading& reading) {
    const auto current = static_cast<std::int64_t>(*reading.value);
    if (rule.value && current <= *rule.value) return true;
    return rule.percent && reading.maximum && current * 100 <= std::int64_t(*reading.maximum) * *rule.percent;
}

}

const Json& defaults() {
    static const Json values{
        {"flask_interval_ms", default_interval},
        {"life_flask_key", "1"}, {"life_flask_percent", 50}, {"life_flask_value", nullptr},
        {"life_flask_cooldown_ms", default_cooldown},
        {"mana_flask_key", "2"}, {"mana_flask_percent", 30}, {"mana_flask_value", nullptr},
        {"mana_flask_cooldown_ms", default_cooldown}
    };
    return values;
}

bool changes_settings(const Json& changes) {
    for (const auto& [key, value] : defaults().items()) {
        if (changes.contains(key)) return true;
    }
    return false;
}

bool valid_key(std::string_view key) {
    return key.size() == 1 && key.front() >= '1' && key.front() <= '5';
}

Settings load(const Json& settings) {
    auto data = defaults();
    for (auto& [key, value] : data.items()) {
        if (settings.contains(key)) value = settings.at(key);
    }
    return {duration(data.at("flask_interval_ms"), 50, 5000, "识别间隔"),
            {rule(data, "life_flask_"), rule(data, "mana_flask_")}};
}

Milliseconds Settings::expiry() const {
    return std::max(Milliseconds(500), interval * 2);
}

Controller::Controller(Settings settings, Now now) : settings_(std::move(settings)), now_(std::move(now)) {}

void Controller::reset_confirmations() {
    hits_.fill(0);
    previous_.reset();
}

bool Controller::due(std::size_t i, const std::optional<ocr::Reading>& reading, State& state) {
    const auto& rule = settings_.rules[i];
    if (!valid(reading)) state.status = "等待读数";
    else if (!rule.percent && !rule.value) state.status = "仅监测";
    else if (!rule.value && !reading->maximum) state.status = "缺少上限";
    else if (!meets(rule, *reading)) state.status = "正常";
    else {
        hits_[i] = std::min(confirmations, hits_[i] + 1);
        if (last_sent_[i] && now_() < *last_sent_[i] + rule.cooldown) state.status = "冷却中";
        else if (hits_[i] < confirmations) state.status = "确认中";
        else return true;
        return false;
    }
    hits_[i] = 0;
    return false;
}

void Controller::record(std::string_view key, const std::array<bool, 2>& ready, std::array<State, 2>& states) {
    const auto now = now_();
    for (std::size_t i = 0; i < states.size(); ++i) {
        if (settings_.rules[i].key != key) continue;
        last_sent_[i] = now;
        if (!ready[i]) continue;
        states[i].sent = true;
        states[i].status = "已发送";
    }
}

std::array<State, 2> Controller::process(const Readings& readings, Clock::time_point captured, const Send& send) {
    std::array<State, 2> states;
    std::array<bool, 2> ready{};
    if (previous_ && captured - *previous_ >= settings_.expiry()) reset_confirmations();
    const bool dead = valid(readings[0]) && readings[0]->value == 0;
    if (dead || now_() - captured >= settings_.expiry()) {
        reset_confirmations();
        for (auto& state : states) state.status = dead ? "生命为零，已暂停" : "读数过期";
    } else {
        previous_ = captured;
        // Evaluate both readings first, even when a shared key will only be sent once.
        for (std::size_t i = 0; i < states.size(); ++i) ready[i] = due(i, readings[i], states[i]);
    }
    for (std::size_t i = 0; i < states.size(); ++i) {
        if (!ready[i] || states[i].sent) continue;
        const auto& key = settings_.rules[i].key;
        if (now_() - captured >= settings_.expiry() || !send(key)) {
            reset_confirmations();
            for (std::size_t j = i; j < states.size(); ++j) {
                if (ready[j]) states[j].status = "暂停发送";
            }
            break;
        }
        record(key, ready, states);
    }
    for (std::size_t i = 0; i < states.size(); ++i) {
        if (!last_sent_[i]) continue;
        states[i].last_sent = last_sent_[i];
        const auto until = *last_sent_[i] + settings_.rules[i].cooldown;
        states[i].remaining = std::max(Milliseconds(0), std::chrono::ceil<Milliseconds>(until - now_()));
    }
    return states;
}

}
