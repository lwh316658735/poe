#pragma once

#include "host.hpp"

namespace poe {

class CoordinateOverlay {
public:
    struct Result {
        std::optional<ScreenPoint> point;
        std::string_view error;
        std::optional<ScreenPoint> anchor;
    };

    explicit CoordinateOverlay(HINSTANCE instance) : instance_(instance) {}
    ~CoordinateOverlay();
    void show(HWND receiver, UINT result_message, bool rectangle);
    void close();
    std::optional<Result> take_result();

private:
    static LRESULT CALLBACK procedure(HWND window, UINT message, WPARAM wparam, LPARAM lparam);
    LRESULT message(HWND window, UINT message, WPARAM wparam, LPARAM lparam);
    void complete(Result result = {});
    void paint_selection();
    void release_left(HWND window, POINT point);

    HINSTANCE instance_;
    HWND window_ = nullptr;
    HWND receiver_ = nullptr;
    UINT result_message_ = 0;
    HCURSOR cursor_ = nullptr;
    bool registered_ = false;
    bool rectangle_ = false;
    POINT anchor_{}, current_{};
    bool left_down_ = false;
    bool right_down_ = false;
    std::optional<Result> result_;
};

}
