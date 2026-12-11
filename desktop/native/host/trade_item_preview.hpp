#pragma once

#include "browser.hpp"
#include <chrono>

namespace poe {

class TradeItemPreview {
public:
    TradeItemPreview(HINSTANCE instance, const DesktopApp& app);
    ~TradeItemPreview();
    void show(HWND owner, int anchor, const Json& item, std::string fallback);
    void leave();
    void poll();
    void hide();
    void close();

private:
    void create(HWND owner);
    void receive(const Json& request);
    void publish();
    void place(bool visible);

    HINSTANCE instance_;
    const DesktopApp& app_;
    HWND owner_ = nullptr;
    HWND window_ = nullptr;
    std::unique_ptr<Browser> browser_;
    std::optional<std::chrono::steady_clock::time_point> dismiss_at_;
    Json state_;
    std::uint64_t revision_ = 0;
    int anchor_ = 0;
    LONG height_ = 0;
    bool ready_ = false;
    bool failed_ = false;
};

}
