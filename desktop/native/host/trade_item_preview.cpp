#include "trade_item_preview.hpp"
#include "trade_price_layout.hpp"

#include <utility>

namespace poe {
namespace {

constexpr SIZE initial_size{360, 340};
constexpr auto leave_delay = std::chrono::milliseconds(200);
constexpr int maximum_content_height = 32'768;

}

TradeItemPreview::TradeItemPreview(HINSTANCE instance, const DesktopApp& app) : instance_(instance), app_(app) {}
TradeItemPreview::~TradeItemPreview() { close(); }

void TradeItemPreview::create(HWND owner) {
    window_ = CreateWindowExW(WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
        L"STATIC", L"挂牌物品详情", WS_POPUP | WS_CLIPCHILDREN, 0, 0, 1, 1, owner, nullptr, instance_, nullptr);
    if (!window_) throw std::runtime_error("无法创建挂牌物品详情窗口。");
    owner_ = owner;
    browser_ = std::make_unique<Browser>();
    browser_->open(window_, app_.directory, app_.profile, Browser::Page::trade_preview,
        [this](const auto& request) { receive(request); }, [this](const auto& error) {
            app_.diagnostic("挂牌物品详情：" + error);
            failed_ = true;
            hide();
        });
}

void TradeItemPreview::show(HWND owner, int anchor, const Json& item, std::string fallback) {
    if (!window_) create(owner);
    dismiss_at_.reset();
    anchor_ = anchor;
    height_ = initial_size.cy;
    state_ = {{"revision", std::to_string(++revision_)}, {"item", item}, {"fallback", std::move(fallback)}};
    place(false);
    publish();
}

void TradeItemPreview::leave() {
    if (!state_.is_null()) dismiss_at_ = std::chrono::steady_clock::now() + leave_delay;
}

void TradeItemPreview::poll() {
    if (failed_) { close(); return; }
    if (!dismiss_at_ || std::chrono::steady_clock::now() < *dismiss_at_) return;
    RECT bounds{};
    POINT cursor{};
    if (IsWindowVisible(window_) && GetWindowRect(window_, &bounds) && GetCursorPos(&cursor) && PtInRect(&bounds, cursor)) return;
    hide();
}

void TradeItemPreview::hide() {
    dismiss_at_.reset();
    state_ = nullptr;
    if (window_) ShowWindow(window_, SW_HIDE);
}

void TradeItemPreview::close() {
    hide();
    ready_ = failed_ = false;
    browser_.reset();
    if (auto window = std::exchange(window_, nullptr)) DestroyWindow(window);
    owner_ = nullptr;
}

void TradeItemPreview::publish() {
    if (ready_ && !state_.is_null()) browser_->send({{"v", 1}, {"event", "trade.preview.changed"}, {"data", state_}});
}

void TradeItemPreview::place(bool visible) {
    RECT parent{};
    MONITORINFO info{};
    info.cbSize = sizeof(info);
    const auto dpi = GetDpiForWindow(owner_);
    if (!dpi || !GetWindowRect(owner_, &parent) ||
        !GetMonitorInfoW(MonitorFromWindow(owner_, MONITOR_DEFAULTTONEAREST), &info)) return;
    const auto anchor = parent.top + MulDiv(anchor_, dpi, USER_DEFAULT_SCREEN_DPI);
    const auto bounds = trade_preview_bounds(info.rcWork, parent, anchor, {initial_size.cx, height_}, dpi);
    if (IsRectEmpty(&bounds)) { ShowWindow(window_, SW_HIDE); return; }
    if (!visible) ShowWindow(window_, SW_HIDE);
    if (SetWindowPos(window_, HWND_TOPMOST, bounds.left, bounds.top, bounds.right - bounds.left, bounds.bottom - bounds.top,
        SWP_NOACTIVATE | (visible ? SWP_SHOWWINDOW : 0))) browser_->resize(window_);
}

void TradeItemPreview::receive(const Json& request) {
    const auto id = text(request, "id");
    if (integer(request, "v") != 1 || id.empty() || id.size() > 128) return;
    const auto method = text(request, "method");
    if (method == "trade.preview.ready") {
        ready_ = true;
        publish();
    } else if (method == "trade.preview.layout") {
        const auto& params = member(request, "params");
        const auto& height = member(params, "height");
        if (!state_.is_null() && text(params, "revision") == text(state_, "revision") &&
            height.is_number_integer() && height > 0 && height <= maximum_content_height) {
            height_ = height.get<LONG>();
            place(true);
        }
    }
    browser_->send({{"v", 1}, {"id", id}, {"result", Json::object()}});
}

}
