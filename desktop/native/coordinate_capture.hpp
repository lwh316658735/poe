#pragma once

#include "platform.hpp"

#include <functional>

namespace poe {

struct ScreenPoint { int x; int y; };

struct CoordinateCaptureRequest {
    std::string session;
    std::string expected_resolution;
    std::string item_name;
    bool rectangle = false;
};

class CoordinateCapture {
public:
    using Prepare = std::function<WindowInfo(std::string_view)>;
    using Read = std::function<Json(const WindowInfo&, ScreenPoint, std::string_view)>;
    using Enter = std::function<void(std::string_view)>;
    using Leave = std::function<void(bool restore)>;

    CoordinateCapture(Prepare prepare, Read read, Enter enter, Leave leave);
    bool active() const { return pending_.has_value(); }
    bool rectangle() const { return pending_ && pending_->rectangle; }
    bool matches(std::string_view session) const;
    void start(const CoordinateCaptureRequest& request);
    Json finish(std::optional<ScreenPoint> point = {}, std::string_view error = {},
                std::optional<ScreenPoint> anchor = {});
    void discard();

private:
    struct Pending { std::string session, item_name; WindowInfo window; bool rectangle; };
    Prepare prepare_;
    Read read_;
    Enter enter_;
    Leave leave_;
    std::optional<Pending> pending_;
};

}
