#pragma once

#include "host.hpp"

namespace poe {

class MainWindowLayout {
public:
    static constexpr int minimum_width = 820;
    static constexpr int minimum_height = 620;

    MainWindowLayout(const DesktopApp& app, UINT_PTR timer) : app_(app), timer_(timer) {}
    int prepare(HWND window, const RECT& area);
    void begin_tracking();
    void resized(WPARAM mode);
    void flush();

private:
    const DesktopApp& app_;
    UINT_PTR timer_;
    HWND window_ = nullptr;
    bool tracking_ = false;
    std::optional<MainWindowSize> previous_;
    std::optional<MainWindowSize> pending_;
};

}
