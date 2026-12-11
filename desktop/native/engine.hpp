#pragma once

#include "coordinate_capture.hpp"

#include <functional>
#include <memory>
#include <stop_token>

namespace poe {

struct TradeItemTarget {
    WindowInfo window;
    std::pair<int, int> cursor;
};

class Engine {
public:
    using Emit = std::function<void(std::string, Json)>;

    explicit Engine(Emit emit, std::unique_ptr<Platform> platform = windows_platform());
    ~Engine();
    Engine(const Engine&) = delete;
    Engine& operator=(const Engine&) = delete;

    void start(std::string kind, std::string id, const Json& documents, bool delayed = false);
    void stop(std::string_view kind, std::string_view id = {});
    void stop_all();
    Json state() const;
    Json window_status() const;
    WindowInfo prepare_coordinate_capture(std::string_view expected_resolution) const;
    Json capture_coordinate(const WindowInfo& target, ScreenPoint point) const;
    std::optional<TradeItemTarget> trade_target() const;
    std::string copy_trade_item(const TradeItemTarget& target, std::stop_token stop);

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

}
