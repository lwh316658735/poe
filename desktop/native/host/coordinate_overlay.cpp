#include "coordinate_overlay.hpp"

#include <windowsx.h>

namespace poe {
namespace {

constexpr wchar_t overlay_class[] = L"PoeCoordinateOverlay";
// Fully transparent layered windows pass clicks through in Windows.
constexpr BYTE overlay_opacity = 1;

}

CoordinateOverlay::~CoordinateOverlay() {
    close();
    if (registered_) UnregisterClassW(overlay_class, instance_);
}

void CoordinateOverlay::show(HWND receiver, UINT result_message) {
    if (!registered_) {
        cursor_ = LoadCursorW(nullptr, IDC_CROSS);
        WNDCLASSW type{};
        type.lpfnWndProc = procedure;
        type.hInstance = instance_;
        type.hCursor = cursor_;
        type.hbrBackground = static_cast<HBRUSH>(GetStockObject(BLACK_BRUSH));
        type.lpszClassName = overlay_class;
        if (!cursor_ || !RegisterClassW(&type)) throw std::runtime_error("无法初始化坐标采集窗口");
        registered_ = true;
    }
    const auto x = GetSystemMetrics(SM_XVIRTUALSCREEN), y = GetSystemMetrics(SM_YVIRTUALSCREEN);
    const auto width = GetSystemMetrics(SM_CXVIRTUALSCREEN), height = GetSystemMetrics(SM_CYVIRTUALSCREEN);
    if (width <= 0 || height <= 0) throw std::runtime_error("无法取得显示器范围");
    receiver_ = receiver;
    result_message_ = result_message;
    window_ = CreateWindowExW(WS_EX_TOPMOST | WS_EX_LAYERED | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW,
        overlay_class, L"坐标采集", WS_POPUP, x, y, width, height, nullptr, nullptr, instance_, this);
    if (!window_ || !SetLayeredWindowAttributes(window_, 0, overlay_opacity, LWA_ALPHA) ||
        !SetWindowPos(window_, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW)) {
        throw std::runtime_error("无法显示坐标采集窗口");
    }
    SetCursor(cursor_);
}

void CoordinateOverlay::close() {
    if (auto window = std::exchange(window_, nullptr)) {
        DestroyWindow(window);
        if (GetCursor() == cursor_) SetCursor(LoadCursorW(nullptr, IDC_ARROW));
    }
    result_.reset();
    left_down_ = right_down_ = false;
}

std::optional<CoordinateOverlay::Result> CoordinateOverlay::take_result() {
    return std::exchange(result_, std::nullopt);
}

void CoordinateOverlay::complete(Result result) {
    if (result_) return;
    result_ = result;
    PostMessageW(receiver_, result_message_, 0, 0);
}

LRESULT CALLBACK CoordinateOverlay::procedure(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    if (message == WM_NCCREATE) {
        const auto* create = reinterpret_cast<CREATESTRUCTW*>(lparam);
        SetWindowLongPtrW(window, GWLP_USERDATA, reinterpret_cast<LONG_PTR>(create->lpCreateParams));
    }
    auto* overlay = reinterpret_cast<CoordinateOverlay*>(GetWindowLongPtrW(window, GWLP_USERDATA));
    return overlay ? overlay->message(window, message, wparam, lparam) : DefWindowProcW(window, message, wparam, lparam);
}

LRESULT CoordinateOverlay::message(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    switch (message) {
    case WM_MOUSEACTIVATE: return MA_NOACTIVATE;
    case WM_LBUTTONDOWN: left_down_ = true; return 0;
    case WM_RBUTTONDOWN: right_down_ = true; return 0;
    case WM_LBUTTONUP:
        if (std::exchange(left_down_, false) && !right_down_) {
            POINT point{GET_X_LPARAM(lparam), GET_Y_LPARAM(lparam)};
            if (ClientToScreen(window, &point)) complete({ScreenPoint{static_cast<int>(point.x), static_cast<int>(point.y)}, {}});
            else complete({{}, "无法换算采集位置"});
        }
        return 0;
    case WM_RBUTTONUP:
        if (std::exchange(right_down_, false)) complete();
        return 0;
    case WM_CLOSE: complete(); return 0;
    default: return DefWindowProcW(window, message, wparam, lparam);
    }
}

}
