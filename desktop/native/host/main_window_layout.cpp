#include "main_window_layout.hpp"

#include <algorithm>
#include <utility>

namespace poe {
namespace {

constexpr UINT save_delay_ms = 300;
constexpr int default_width_limit = 1680;
constexpr int default_height_limit = 1080;

int window_dpi(HWND window) {
    const auto dpi = GetDpiForWindow(window);
    return dpi ? static_cast<int>(dpi) : USER_DEFAULT_SCREEN_DPI;
}

int fit_dimension(int saved, int available, int minimum, int default_limit, int dpi) {
    const int scaled = MulDiv(saved ? saved : default_limit, dpi, USER_DEFAULT_SCREEN_DPI);
    const int desired = scaled < 0 ? available : scaled;
    const int preferred = saved ? desired : std::min(available * 9 / 10, desired);
    return std::clamp(preferred, std::min(available, minimum), available);
}

std::optional<MainWindowSize> read_size(HWND window, bool maximized) {
    RECT bounds{};
    if (maximized) {
        WINDOWPLACEMENT placement{};
        placement.length = sizeof(placement);
        if (!GetWindowPlacement(window, &placement)) return {};
        bounds = placement.rcNormalPosition;
    } else if (!GetWindowRect(window, &bounds)) return {};

    // Store the outer dimensions at 96 DPI, including the restored size when maximized.
    const int dpi = window_dpi(window);
    const auto width = MulDiv(bounds.right - bounds.left, USER_DEFAULT_SCREEN_DPI, dpi);
    const auto height = MulDiv(bounds.bottom - bounds.top, USER_DEFAULT_SCREEN_DPI, dpi);
    if (width <= 0 || height <= 0) return {};
    return MainWindowSize{width, height, maximized};
}

}

int MainWindowLayout::prepare(HWND window, const RECT& area) {
    window_ = window;
    std::optional<MainWindowSize> saved;
    try { saved = app_.load_main_window_size(); }
    catch (const std::exception& error) { app_.diagnostic(std::string("无法读取主窗口尺寸，将使用默认大小：") + error.what()); }
    if (!IsRectEmpty(&area)) {
        const int width = area.right - area.left, height = area.bottom - area.top;
        const int dpi = window_dpi(window_);
        const auto outer_width = fit_dimension(saved ? saved->width : 0, width, minimum_width, default_width_limit, dpi);
        const auto outer_height = fit_dimension(saved ? saved->height : 0, height, minimum_height, default_height_limit, dpi);
        if (!SetWindowPos(window_, nullptr, area.left + (width - outer_width) / 2,
                area.top + (height - outer_height) / 2, outer_width, outer_height, SWP_NOZORDER | SWP_NOACTIVATE)) {
            app_.diagnostic("Windows 未能调整主窗口的启动尺寸");
        }
    }
    return saved && saved->maximized ? SW_SHOWMAXIMIZED : SW_SHOW;
}

void MainWindowLayout::begin_tracking() {
    previous_ = read_size(window_, IsZoomed(window_) != FALSE);
    tracking_ = true;
}

void MainWindowLayout::resized(WPARAM mode) {
    if (!tracking_ || (mode != SIZE_RESTORED && mode != SIZE_MAXIMIZED) || !IsWindowVisible(window_)) return;
    const auto size = read_size(window_, mode == SIZE_MAXIMIZED);
    if (!size || size == pending_) return;
    if (size == previous_) {
        pending_.reset();
        KillTimer(window_, timer_);
        return;
    }
    pending_ = size;
    if (!SetTimer(window_, timer_, save_delay_ms, nullptr)) flush();
}

void MainWindowLayout::flush() {
    KillTimer(window_, timer_);
    if (!pending_) return;
    try {
        app_.save_main_window_size(*pending_);
        previous_ = std::exchange(pending_, std::nullopt);
    } catch (const std::exception& error) {
        app_.diagnostic(std::string("无法保存主窗口尺寸：") + error.what());
    }
}

}
