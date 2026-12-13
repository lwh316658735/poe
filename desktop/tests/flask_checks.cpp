#include "flask.hpp"

#include <iostream>

namespace {
using namespace poe;
using namespace poe::flask;
using namespace std::chrono_literals;

void check(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

ocr::Reading amount(int current, std::optional<int> maximum = {}) {
    return {"正常", {}, current, 1.0, maximum};
}

struct Scenario {
    Clock::time_point now{};
    std::string keys;
    Controller controller;

    explicit Scenario(const Json& settings = {}) : controller(load(settings), [this] { return now; }) {}

    auto sample(const Readings& readings, Milliseconds elapsed = 100ms) {
        now += elapsed;
        return controller.process(readings, now, [this](std::string_view key) {
            keys += key;
            return true;
        });
    }
};

void settings_checks() {
    const auto initial = load({{"old_setting", "保留"}});
    check(initial.interval == 100ms && initial.expiry() == 500ms, "default interval");
    const auto& [life, mana] = initial.rules;
    check(life.percent == 50 && !life.value && life.key == "1" && life.cooldown == 2s, "life defaults");
    check(mana.percent == 30 && !mana.value && mana.key == "2" && mana.cooldown == 2s, "mana defaults");
    const Json invalid[] = {
        {{"life_flask_key", "0"}}, {{"mana_flask_key", "Ctrl+1"}}, {{"mana_flask_key", 5}},
        {{"life_flask_value", -1}}, {{"life_flask_value", 2147483648LL}}, {{"mana_flask_percent", 101}},
        {{"life_flask_percent", 1.1}}, {{"flask_interval_ms", 49}}, {{"flask_interval_ms", 5001}},
        {{"life_flask_cooldown_ms", 99}}, {{"mana_flask_cooldown_ms", 600001}}
    };
    for (const auto& changes : invalid) {
        try { load(changes); }
        catch (const std::runtime_error&) { continue; }
        throw std::runtime_error("accepted invalid settings " + changes.dump());
    }
}

void threshold_checks() {
    Scenario f({{"life_flask_value", 80}, {"mana_flask_value", 0}, {"mana_flask_key", "4"}});
    f.sample({amount(80, 100), amount(0)});
    check(f.keys.empty(), "single sample triggered");
    const auto both = f.sample({amount(900000000, 1800000000), amount(3, 10)});
    check(f.keys == "14" && both[0].sent && both[1].sent, "inclusive OR, large ratio or key order");
    Scenario fixed({{"life_flask_percent", nullptr}, {"life_flask_value", 15}, {"mana_flask_percent", nullptr}});
    const Readings single{amount(15), amount(0, 10)};
    fixed.sample(single);
    check(fixed.sample(single)[1].status == "仅监测" && fixed.keys == "1", "fixed only or monitoring only");
    Scenario ratio;
    const Readings above{amount(5001, 10001), amount(31, 101)};
    ratio.sample(above);
    ratio.sample(above);
    ratio.sample({amount(1), amount(0)});
    check(ratio.sample({amount(1), amount(0)})[0].status == "缺少上限" && ratio.keys.empty(),
          "rounded up threshold or missing denominator");
}

void cooldown_checks() {
    Scenario f({{"mana_flask_cooldown_ms", 500}});
    const Readings low{amount(25, 100), amount(0, 100)};
    f.sample(low);
    f.sample(low);
    check(f.sample(low, 400ms)[0].remaining == 1600ms && f.keys == "12", "early repeat");
    f.sample(low);
    check(f.keys == "122", "mana should repeat independently");
    for (int i = 0; i < 15; ++i) f.sample(low);
    check(f.keys == "1222212", "cooldown boundary or repeat order");
    Scenario shared({{"life_flask_key", "3"}, {"mana_flask_key", "3"}, {"mana_flask_cooldown_ms", 100}});
    shared.sample(low);
    auto states = shared.sample(low);
    check(shared.keys == "3" && states[0].remaining == 2s && states[1].remaining == 100ms, "shared key duplicate");
    states = shared.sample(low);
    check(shared.keys == "33" && states[0].remaining == 2s, "shared key did not reset both cooldowns");
    Scenario gap({{"mana_flask_key", "1"}, {"mana_flask_cooldown_ms", 100}});
    gap.sample(low);
    gap.sample({low[0], {}});
    gap.sample(low);
    check(gap.keys == "1", "shared key masked a missing mana sample");
    Scenario monitor({{"mana_flask_key", "1"}, {"mana_flask_percent", nullptr}});
    monitor.sample(low);
    states = monitor.sample(low);
    check(monitor.keys == "1" && states[0].sent && !states[1].sent && states[1].status == "仅监测",
          "shared key reported an inactive rule as triggered");
}

void safety_checks() {
    const Readings low{amount(10, 100), amount(0, 10)};
    Scenario f;
    f.sample(low);
    const auto dead = f.sample({amount(0, 100), low[1]});
    check(!dead[0].sent && !dead[1].sent && f.keys.empty(), "dead character sent keys");
    f.sample(low);
    f.sample({ocr::Reading{"失败", {}, {}, {}}, amount(10, 9)});
    f.sample(low);
    f.sample(low, 500ms);
    check(f.keys.empty(), "invalid readings or sampling gap reused confirmations");
    f.controller.process(low, f.now - 500ms, [](auto) -> bool { throw std::runtime_error("stale input"); });
    f.sample(low);
    f.controller.reset_confirmations();
    f.sample(low);
    check(f.keys.empty(), "stale or paused data survived");
    int attempts = 0;
    f.now += 100ms;
    const auto rejected = f.controller.process(low, f.now, [&](auto) { ++attempts; return false; });
    check(attempts == 1 && !rejected[0].last_sent && !rejected[1].sent, "rejected input recorded or continued");
    f.sample(low);
    check(f.keys.empty(), "input rejection kept confirmations");
    f.sample({std::nullopt, low[1]});
    check(f.keys == "2", "invalid life blocked valid mana");
}
}

int main() {
    try {
        settings_checks();
        threshold_checks();
        cooldown_checks();
        safety_checks();
        std::cout << "Flask checks passed\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
