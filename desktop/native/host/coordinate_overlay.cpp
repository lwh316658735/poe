#include "coordinate_overlay.hpp"

#include <windowsx.h>
#include <algorithm>

namespace poe {
namespace {

constexpr wchar_t overlay_class[] = L"PoeCoordinateOverlay";
// Fully transparent layered windows pass clicks through in Windows.
constexpr BYTE overlay_opacity = 1;
constexpr BYTE selection_opacity = 86;

}

CoordinateOverlay::~CoordinateOverlay() {
    close();
    if (registered_) UnregisterClassW(overlay_class, instance_);
}

void CoordinateOverlay::show(HWND receiver, UINT result_message, bool rectangle) {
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
    rectangle_ = rectangle;
    window_ = CreateWindowExW(WS_EX_TOPMOST | WS_EX_LAYERED | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW,
        overlay_class, L"坐标采集", WS_POPUP, x, y, width, height, nullptr, nullptr, instance_, this);
    if (!window_ || !SetLayeredWindowAttributes(window_, 0, rectangle ? selection_opacity : overlay_opacity, LWA_ALPHA) ||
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

void CoordinateOverlay::paint_selection() {
    PAINTSTRUCT paint{};
    const auto dc = BeginPaint(window_, &paint);
    FillRect(dc, &paint.rcPaint, static_cast<HBRUSH>(GetStockObject(BLACK_BRUSH)));
    if (left_down_) {
        RECT box{std::min(anchor_.x, current_.x), std::min(anchor_.y, current_.y),
                 std::max(anchor_.x, current_.x) + 1, std::max(anchor_.y, current_.y) + 1};
        FrameRect(dc, &box, static_cast<HBRUSH>(GetStockObject(WHITE_BRUSH)));
    }
    EndPaint(window_, &paint);
}

void CoordinateOverlay::release_left(HWND window, POINT point) {
    if (!std::exchange(left_down_, false) || right_down_) return;
    if (!ClientToScreen(window, &point) || (rectangle_ && !ClientToScreen(window, &anchor_))) {
        complete({{}, "无法换算采集位置", {}});
        return;
    }
    Result result{ScreenPoint{static_cast<int>(point.x), static_cast<int>(point.y)}, {}, {}};
    if (rectangle_) result.anchor = ScreenPoint{static_cast<int>(anchor_.x), static_cast<int>(anchor_.y)};
    complete(result);
}

LRESULT CoordinateOverlay::message(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    switch (message) {
    case WM_MOUSEACTIVATE: return MA_NOACTIVATE;
    case WM_LBUTTONDOWN:
        left_down_ = true;
        anchor_ = current_ = {GET_X_LPARAM(lparam), GET_Y_LPARAM(lparam)};
        return 0;
    case WM_MOUSEMOVE:
        if (rectangle_ && left_down_) {
            current_ = {GET_X_LPARAM(lparam), GET_Y_LPARAM(lparam)};
            InvalidateRect(window, nullptr, FALSE);
        }
        return 0;
    case WM_PAINT:
        if (!rectangle_ || !window_) return DefWindowProcW(window, message, wparam, lparam);
        paint_selection();
        return 0;
    case WM_RBUTTONDOWN: right_down_ = true; return 0;
    case WM_LBUTTONUP:
        release_left(window, {GET_X_LPARAM(lparam), GET_Y_LPARAM(lparam)});
        return 0;
    case WM_RBUTTONUP:
        if (std::exchange(right_down_, false)) complete();
        return 0;
    case WM_CLOSE: complete(); return 0;
    default: return DefWindowProcW(window, message, wparam, lparam);
    }
}

}
