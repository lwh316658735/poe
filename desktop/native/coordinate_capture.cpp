#include "coordinate_capture.hpp"

#include <algorithm>

namespace poe {

CoordinateCapture::CoordinateCapture(Prepare prepare, Read read, Enter enter, Leave leave)
    : prepare_(std::move(prepare)), read_(std::move(read)), enter_(std::move(enter)), leave_(std::move(leave)) {}

bool CoordinateCapture::matches(std::string_view session) const {
    return pending_ && pending_->session == session;
}

void CoordinateCapture::start(const CoordinateCaptureRequest& request) {
    if (pending_) throw std::runtime_error("已有坐标正在采集");
    const auto window = prepare_(request.expected_resolution);
    if (request.rectangle && !request.item_name.empty()) throw std::runtime_error("区域框选不能写入物品坐标");
    pending_ = Pending{request.session, request.item_name, window, request.rectangle};
    try {
        enter_(request.session);
    } catch (...) {
        pending_.reset();
        leave_(true);
        throw;
    }
}

Json CoordinateCapture::finish(std::optional<ScreenPoint> point, std::string_view error, std::optional<ScreenPoint> anchor) {
    if (!pending_) return nullptr;
    auto pending = std::move(*pending_);
    pending_.reset();
    // Read the game geometry before restoring the main window, which can change foreground focus.
    struct Restore { Leave& leave; ~Restore() { leave(true); } } restore{leave_};
    Json result = {{"session", pending.session}, {"status", "cancelled"}};
    try {
        if (!error.empty()) throw std::runtime_error(std::string(error));
        if (point) {
            auto position = read_(pending.window, *point, pending.item_name);
            if (pending.rectangle) {
                if (!anchor) throw std::runtime_error("请用左键拖动框选区域");
                const auto first = read_(pending.window, *anchor, {});
                for (const auto axis : {"x", "y"}) {
                    const auto a = integer(first, axis), b = integer(position, axis);
                    position[axis] = std::min(a, b);
                    position[*axis == 'x' ? "width" : "height"] = std::max(a, b) - std::min(a, b) + 1;
                }
            }
            result.update(position);
            result["status"] = "captured";
        }
    } catch (const std::exception& failure) {
        result["status"] = "error";
        result["error"] = failure.what();
    }
    return result;
}

void CoordinateCapture::discard() {
    if (!pending_) return;
    pending_.reset();
    leave_(false);
}

}
