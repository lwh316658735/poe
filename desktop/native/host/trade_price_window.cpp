#include "trade_price_window.hpp"

#include <utility>

namespace poe {
namespace {

constexpr wchar_t window_class[] = L"PoeTradePrices";
constexpr int minimum_content_height = 80;
constexpr int maximum_reported_height = 32'768;

}

TradePriceWindow::TradePriceWindow(HINSTANCE instance, const DesktopApp& app, std::function<void()> on_dismiss,
                                   std::function<void(const Json&)> on_search, std::function<void()> on_more)
    : instance_(instance), app_(app), on_dismiss_(std::move(on_dismiss)), on_search_(std::move(on_search)),
      on_more_(std::move(on_more)), item_preview_(instance, app) {}

TradePriceWindow::~TradePriceWindow() {
    close();
    if (registered_) UnregisterClassW(window_class, instance_);
}

void TradePriceWindow::anchor(const TradeItemTarget& target) {
    hide();
    target_ = target;
    GetWindowThreadProcessId(reinterpret_cast<HWND>(target.window.handle), &game_process_);
}

bool TradePriceWindow::focused() const {
    if (!window_) return false;
    const auto foreground = GetForegroundWindow();
    return foreground && (foreground == window_ || IsChild(window_, foreground) || GetAncestor(foreground, GA_ROOTOWNER) == window_);
}

HWND TradePriceWindow::game_window() const {
    if (!target_ || !game_process_) return nullptr;
    const auto game = reinterpret_cast<HWND>(target_->window.handle);
    DWORD process = 0;
    GetWindowThreadProcessId(game, &process);
    return process == game_process_ && IsWindowVisible(game) && !IsIconic(game) ? game : nullptr;
}

bool TradePriceWindow::active_context() const {
    const auto game = game_window();
    return game && (GetForegroundWindow() == game || focused());
}

void TradePriceWindow::update(Json state) {
    if (!active_context()) return;
    item_preview_.hide();
    const auto status = text(state, "status");
    if (status == "ready") {
        preferred_size_ = trade_price_draft_size;
        if (member(state, "modifiers").empty()) preferred_size_.cx = trade_price_compact_width;
    } else if (status == "result") {
        preferred_size_.cx = trade_price_results_width;
    } else if (status == "restoringMore" || status == "moreError") {
        if (text(state_, "status") != "result") return;
        const auto message = text(state, "message");
        state = std::move(state_);
        state["morePending"] = status == "restoringMore";
        state["moreError"] = message;
    }
    state["layoutId"] = std::to_string(++layout_id_);
    state_ = std::move(state);
    try {
        if (!window_) create();
        if (ready_) present();
    } catch (const std::exception& error) { failed(error.what()); }
}

void TradePriceWindow::poll() {
    if (failed_) close();
    else if (target_ && !active_context()) dismiss();
    else item_preview_.poll();
}

void TradePriceWindow::create() {
    if (!registered_) {
        WNDCLASSW type{};
        type.lpfnWndProc = procedure;
        type.hInstance = instance_;
        type.hCursor = LoadCursorW(nullptr, IDC_ARROW);
        type.hbrBackground = static_cast<HBRUSH>(GetStockObject(BLACK_BRUSH));
        type.lpszClassName = window_class;
        if (!RegisterClassW(&type)) throw std::runtime_error("无法注册查价浮窗");
        registered_ = true;
    }
    const auto [x, y] = target_->cursor;
    window_ = CreateWindowExW(WS_EX_TOPMOST | WS_EX_TOOLWINDOW, window_class,
        L"查价结果", WS_POPUP | WS_CLIPCHILDREN, x, y, 1, 1,
        nullptr, nullptr, instance_, this);
    if (!window_) throw std::runtime_error("无法创建查价浮窗");
    browser_ = std::make_unique<Browser>();
    browser_->visible(false);
    browser_->open(window_, app_.directory, app_.profile, Browser::Page::trade_prices,
        [this](const auto& request) { receive(request); }, [this](const auto& error) { failed(error); });
}

void TradePriceWindow::present() {
    if (state_.is_null() || !active_context()) return;
    place();
    browser_->send({{"v", 1}, {"event", "trade.price.changed"}, {"data", state_}});
    browser_->visible(true);
}

void TradePriceWindow::place() {
    const POINT cursor{target_->cursor.first, target_->cursor.second};
    const auto monitor = MonitorFromPoint(cursor, MONITOR_DEFAULTTONEAREST);
    MONITORINFO info{};
    info.cbSize = sizeof(info);
    if (!GetMonitorInfoW(monitor, &info)) {
        throw std::runtime_error("无法取得查价浮窗所在的显示器范围");
    }
    if (MonitorFromWindow(window_, MONITOR_DEFAULTTONEAREST) != monitor &&
        !SetWindowPos(window_, nullptr, cursor.x, cursor.y, 1, 1, SWP_NOACTIVATE | SWP_NOZORDER)) {
        throw std::runtime_error("无法移动查价浮窗到鼠标所在的显示器");
    }
    const auto side_width = preferred_size_.cx == trade_price_results_width
        ? trade_price_results_side_width : trade_price_minimum_side_width;
    const auto bounds = trade_price_bounds(info.rcWork, cursor, preferred_size_, GetDpiForWindow(window_), side_width);
    if (IsRectEmpty(&bounds)) throw std::runtime_error("查价浮窗所在的显示器空间不足");
    RECT current{};
    if (IsWindowVisible(window_) && GetWindowRect(window_, &current) && EqualRect(&bounds, &current)) return;
    item_preview_.hide();
    if (!SetWindowPos(window_, HWND_TOPMOST, bounds.left, bounds.top, bounds.right - bounds.left,
                      bounds.bottom - bounds.top, SWP_NOACTIVATE | SWP_SHOWWINDOW)) {
        throw std::runtime_error("无法显示查价浮窗");
    }
}

void TradePriceWindow::update_height(const Json& params) {
    if (state_.is_null() || !active_context() || text(params, "layoutId") != text(state_, "layoutId")) return;
    const auto& value = member(params, "height");
    if (!value.is_number_integer() || value <= 0 || value > maximum_reported_height) return;
    const auto height = std::max(minimum_content_height, value.get<int>());
    if (preferred_size_.cy == height) return;
    preferred_size_.cy = height;
    place();
}

void TradePriceWindow::preview(const Json& params) {
    if (!active_context() || !IsWindowVisible(window_) || text(state_, "status") != "result" ||
        text(params, "layoutId") != text(state_, "layoutId")) return;
    const auto id = text(params, "rowId");
    if (id.empty()) { item_preview_.leave(); return; }
    const auto& anchor = member(params, "anchor");
    if (!anchor.is_number_integer() || anchor < 0 || anchor > maximum_reported_height) return;
    const auto& rows = member(state_, "rows");
    const auto row = std::ranges::find_if(rows, [&](const auto& entry) { return text(entry, "id") == id; });
    if (row != rows.end()) item_preview_.show(window_, anchor.get<int>(), member(*row, "item"), text(state_, "item"));
}

void TradePriceWindow::receive(const Json& request) {
    if (integer(request, "v") != 1) return;
    const auto id = text(request, "id");
    const auto method = text(request, "method");
    if (id.empty() || id.size() > 128) return;
    Json response{{"v", 1}, {"id", id}};
    try {
        if (method == "trade.price.ready") {
            ready_ = true;
            present();
        } else if (method == "trade.price.close") {
            PostMessageW(window_, WM_CLOSE, 0, 0);
        } else if (method == "trade.price.layout") {
            update_height(member(request, "params"));
        } else if (method == "trade.price.preview") {
            preview(member(request, "params"));
        } else if (method == "trade.price.search") {
            if (!active_context() || !IsWindowVisible(window_)) throw std::runtime_error("查价浮窗已关闭，请重新读取物品。");
            on_search_(member(request, "params"));
        } else if (method == "trade.price.more") {
            const auto& params = member(request, "params");
            if (!active_context() || !IsWindowVisible(window_) || text(state_, "status") != "result" ||
                text(params, "layoutId") != text(state_, "layoutId") || member(state_, "hasMore") != true) {
                throw std::runtime_error("挂牌结果已更新，请重新操作。");
            }
            on_more_();
        } else throw std::runtime_error("未知的查价浮窗命令。");
        response["result"] = Json::object();
    } catch (const std::exception& error) {
        response["error"] = {{"message", error.what()}};
        if (method == "trade.price.ready" || method == "trade.price.layout") failed(error.what());
    }
    if (browser_) browser_->send(response);
}

void TradePriceWindow::dismiss() {
    hide();
    on_dismiss_();
}

void TradePriceWindow::failed(std::string_view message) {
    app_.diagnostic("查价浮窗：" + std::string(message));
    failed_ = true;
    dismiss();
}

void TradePriceWindow::hide() {
    item_preview_.hide();
    const auto game = game_window();
    target_.reset();
    game_process_ = 0;
    if (game && focused()) SetForegroundWindow(game);
    preferred_size_ = trade_price_loading_size;
    const bool had_state = !std::exchange(state_, nullptr).is_null();
    if (browser_) {
        if (ready_ && had_state) browser_->send({{"v", 1}, {"event", "trade.price.changed"}, {"data", nullptr}});
        browser_->visible(false);
    }
    if (window_) ShowWindow(window_, SW_HIDE);
}

void TradePriceWindow::close() {
    hide();
    item_preview_.close();
    ready_ = failed_ = false;
    browser_.reset();
    if (auto window = std::exchange(window_, nullptr)) DestroyWindow(window);
}

LRESULT CALLBACK TradePriceWindow::procedure(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    if (message == WM_NCCREATE) {
        const auto* create = reinterpret_cast<CREATESTRUCTW*>(lparam);
        SetWindowLongPtrW(window, GWLP_USERDATA, reinterpret_cast<LONG_PTR>(create->lpCreateParams));
    }
    auto* self = reinterpret_cast<TradePriceWindow*>(GetWindowLongPtrW(window, GWLP_USERDATA));
    if (self && message == WM_SIZE && self->browser_) self->browser_->resize(window);
    if (self && message == WM_CLOSE) { self->dismiss(); return 0; }
    return DefWindowProcW(window, message, wparam, lparam);
}

}
