#pragma once

#include "host.hpp"
#include "trade_window_input.hpp"
#include <memory>

namespace poe {

class Hotkeys {
public:
    using Notify = std::function<void(const std::string&, std::string_view)>;
    using CaptureNotify = std::function<void(std::string_view session, std::string_view shortcut, std::string_view error)>;
    using GameAtCursor = std::function<std::uintptr_t()>;
    Hotkeys(Notify notify, CaptureNotify capture_notify, std::function<void(std::string_view)> log, GameAtCursor game_at_cursor);
    ~Hotkeys();
    void configure(const Json& settings, const Json& previous);
    static void validate_changes(const Json& settings, const Json& changes);
    bool available() const;
    std::string trade_warning() const;
    void watch_trade_window(TradeMouseWatch watch);
    void begin_capture(HWND owner, std::string session);
    void cancel_capture(std::string_view session = {});
    static constexpr char toggle_window_action[] = "toggleWindow";
    static constexpr char trade_action[] = "tradeLookup";
    static constexpr char map_analysis_action[] = "mapAnalysis";
    void begin_coordinate_capture(std::string_view session);
    void end_coordinate_capture();

private:
    struct State;
    std::unique_ptr<State> state_;
};

}
