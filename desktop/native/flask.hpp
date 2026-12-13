#pragma once

#include "digit_ocr.hpp"

#include <chrono>
#include <functional>

namespace poe::flask {

using Clock = std::chrono::steady_clock;
using Milliseconds = std::chrono::milliseconds;
using Readings = std::array<std::optional<ocr::Reading>, 2>;

struct Rule {
    std::string key;
    std::optional<int> percent;
    std::optional<int> value;
    Milliseconds cooldown;
};

struct Settings {
    Milliseconds interval;
    std::array<Rule, 2> rules;
    Milliseconds expiry() const;
};

const Json& defaults();
bool changes_settings(const Json& changes);
Settings load(const Json& settings);
bool valid_key(std::string_view key);

struct State {
    std::string status;
    bool sent = false;
    std::optional<Clock::time_point> last_sent;
    Milliseconds remaining{};
};

// Owned by one monitoring session on its worker thread. Only successful key
// sends advance cooldowns. Time is monotonic even if the system clock changes.
class Controller {
public:
    using Now = std::function<Clock::time_point()>;
    using Send = std::function<bool(std::string_view)>;
    explicit Controller(Settings settings, Now now = Clock::now);
    void reset_confirmations();
    std::array<State, 2> process(const Readings& readings, Clock::time_point captured, const Send& send);

private:
    Settings settings_;
    Now now_;
    std::array<int, 2> hits_{};
    std::array<std::optional<Clock::time_point>, 2> last_sent_{};
    std::optional<Clock::time_point> previous_;
    bool due(std::size_t i, const std::optional<ocr::Reading>& reading, State& state);
    void record(std::string_view key, const std::array<bool, 2>& ready, std::array<State, 2>& states);
};

}
