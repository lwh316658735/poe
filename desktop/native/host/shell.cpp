#include "host.hpp"
#include "appearance.hpp"
#include "browser.hpp"
#include "coordinate_overlay.hpp"
#include "hotkeys.hpp"
#include "main_window_layout.hpp"
#include "trade_auth.hpp"
#include "trade_login.hpp"
#include "tray.hpp"
#include "../win_text.hpp"

#include <dwmapi.h>
#include <objbase.h>
#include <algorithm>
#include <deque>
#include <mutex>
#include <utility>

namespace poe {
namespace {

constexpr wchar_t title[] = L"流放之路工具";
constexpr wchar_t window_class[] = L"PoeDesktopWindow";
enum : UINT {
    dispatch_message = WM_APP + 1,
    hotkey_message,
    exit_message,
    tray_message,
    coordinate_capture_message,
};
enum : UINT_PTR { event_timer = 1, smoke_timer, window_size_timer };

RECT work_area(HMONITOR monitor) {
    MONITORINFO info{};
    info.cbSize = sizeof(info);
    return GetMonitorInfoW(monitor, &info) ? info.rcWork : RECT{};
}

void style_caption(HWND window) {
    HIGHCONTRASTW contrast{};
    contrast.cbSize = sizeof(contrast);
    const bool high_contrast = SystemParametersInfoW(SPI_GETHIGHCONTRAST, sizeof(contrast), &contrast, 0) &&
        (contrast.dwFlags & HCF_HIGHCONTRASTON);
    const BOOL dark = !high_contrast;
    // Match the WebView sidebar and status bar. Older Windows versions keep their system colors.
    const COLORREF background = dark ? RGB(17, 25, 35) : DWMWA_COLOR_DEFAULT;
    const COLORREF foreground = dark ? RGB(233, 238, 244) : DWMWA_COLOR_DEFAULT;
    DwmSetWindowAttribute(window, DWMWA_USE_IMMERSIVE_DARK_MODE, &dark, sizeof(dark));
    DwmSetWindowAttribute(window, DWMWA_CAPTION_COLOR, &background, sizeof(background));
    DwmSetWindowAttribute(window, DWMWA_TEXT_COLOR, &foreground, sizeof(foreground));
}

bool apply_panel_transparency(HWND window, int percent) {
    const auto style = GetWindowLongPtrW(window, GWL_EXSTYLE);
    if (!(style & WS_EX_LAYERED)) {
        if (percent == 0) return true;
        if (!SetWindowLongPtrW(window, GWL_EXSTYLE, style | WS_EX_LAYERED)) return false;
    }
    const auto alpha = static_cast<BYTE>(MulDiv(255, 100 - percent, 100));
    if (SetLayeredWindowAttributes(window, 0, alpha, LWA_ALPHA)) return true;

    SetWindowLongPtrW(window, GWL_EXSTYLE, style & ~WS_EX_LAYERED);
    RedrawWindow(window, nullptr, nullptr, RDW_INVALIDATE | RDW_FRAME | RDW_ALLCHILDREN);
    return false;
}

class Shell {
public:
    Shell(HINSTANCE instance, DesktopApp app)
        : instance_(instance), app_(std::move(app)), main_window_layout_(app_, window_size_timer), coordinate_overlay_(instance),
          coordinate_capture_(app_.prepare_coordinate_capture, app_.capture_coordinate,
              [this](auto session) { enter_coordinate_capture(session); },
              [this](bool restore) { leave_coordinate_capture(restore); }) {}
    ~Shell() { coordinate_capture_.discard(); hotkeys_.reset(); destroy_panel(); }
    int run();

private:
    struct Window {
        Shell* shell;
        bool panel;
        HWND handle = nullptr;
        Browser browser;
    };
    static LRESULT CALLBACK procedure(HWND hwnd, UINT id, WPARAM wparam, LPARAM lparam);
    LRESULT message(Window& window, UINT id, WPARAM wparam, LPARAM lparam);
    int create_main();
    void create(Window& window, int x, int y, int width, int height);
    void configure(Json settings);
    Json update_settings(const Json& changes);
    void set_panel_visible(bool show);
    void destroy_panel();
    void dispatch();
    void forward_events();
    void forward_trade_auth();
    Json trade_auth_command(Window& origin, std::string_view method, const Json& params);
    void configure_hotkeys();
    void queue_key_event(Json event);
    void dispatch_hotkeys();
    void close(bool panel);
    void request_close(bool from_tray);
    void hide(bool remember);
    void hide_main();
    void remember_close(bool to_tray);
    void restore();
    void enter_coordinate_capture(std::string_view session);
    void leave_coordinate_capture(bool restore);
    void finish_coordinate_capture(std::optional<ScreenPoint> point = {}, std::string_view error = {});
    void dispatch_coordinate_capture();
    Json coordinate_capture_command(Window& origin, std::string_view method, const Json& params);
    void edit_task_from_panel(const Json& params);
    void failure(const std::string& error);
    Json command(Window& origin, std::string_view method, const Json& params);
    HINSTANCE instance_;
    DesktopApp app_;
    MainWindowLayout main_window_layout_;
    Window main_{this, false, nullptr, Browser{}}, panel_{this, true, nullptr, Browser{}};
    std::unique_ptr<Tray> tray_;
    std::unique_ptr<Hotkeys> hotkeys_;
    CoordinateOverlay coordinate_overlay_;
    CoordinateCapture coordinate_capture_;
    TradeAuth trade_auth_{windows_trade_auth()};
    TradeLoginWindow trade_login_;
    bool trade_login_closed_ = false;
    bool trade_auth_changed_ = false;
    std::deque<std::pair<Window*, Json>> requests_;
    std::deque<Json> key_events_;
    std::mutex key_mutex_;
    Json settings_ = Json::object();
    UINT taskbar_created_ = 0;
    bool dispatching_ = false;
    bool hidden_ = false;
    bool capture_windows_hidden_ = false;
    bool failed_ = false;
};

LRESULT CALLBACK Shell::procedure(HWND hwnd, UINT id, WPARAM wparam, LPARAM lparam) {
    if (id == WM_NCCREATE) {
        const auto* create = reinterpret_cast<CREATESTRUCTW*>(lparam);
        auto* window = static_cast<Window*>(create->lpCreateParams);
        window->handle = hwnd;
        SetWindowLongPtrW(hwnd, GWLP_USERDATA, reinterpret_cast<LONG_PTR>(window));
    }
    auto* window = reinterpret_cast<Window*>(GetWindowLongPtrW(hwnd, GWLP_USERDATA));
    if (!window) return DefWindowProcW(hwnd, id, wparam, lparam);
    try {
        return window->shell->message(*window, id, wparam, lparam);
    } catch (const std::exception& error) {
        window->shell->failure(error.what());
        return 0;
    }
}

void Shell::create(Window& window, int x, int y, int width, int height) {
    const auto style = window.panel ? WS_POPUP | WS_CLIPSIBLINGS | WS_CLIPCHILDREN : WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN;
    const auto ex_style = window.panel ? WS_EX_TOOLWINDOW | WS_EX_TOPMOST : 0;
    const auto hwnd = CreateWindowExW(ex_style, window_class, window.panel ? L"任务面板" : title,
        style, x, y, width, height, nullptr, nullptr, instance_, &window);
    if (!hwnd) throw std::runtime_error("无法创建应用窗口");
    if (!window.panel) style_caption(hwnd);
    window.browser.open(hwnd, app_.directory, app_.profile, window.panel,
        [this, &window](Json request) {
            if (requests_.size() >= 128) return;
            requests_.emplace_back(&window, std::move(request));
            PostMessageW(main_.handle, dispatch_message, 0, 0);
        }, [this](std::string error) { failure(error); });
}

int Shell::create_main() {
    POINT cursor{};
    GetCursorPos(&cursor);
    const auto area = work_area(MonitorFromPoint(cursor, MONITOR_DEFAULTTONEAREST));
    if (IsRectEmpty(&area)) {
        create(main_, CW_USEDEFAULT, CW_USEDEFAULT, 1180, 820);
    } else {
        const int width = area.right - area.left, height = area.bottom - area.top;
        create(main_, area.left, area.top, std::min(width, MainWindowLayout::minimum_width),
            std::min(height, MainWindowLayout::minimum_height));
    }
    return main_window_layout_.prepare(main_.handle, area);
}

int Shell::run() {
    WNDCLASSW type{};
    type.hInstance = instance_;
    type.lpfnWndProc = procedure;
    type.lpszClassName = window_class;
    type.hIcon = LoadIconW(instance_, MAKEINTRESOURCEW(101));
    type.hCursor = LoadCursorW(nullptr, IDC_ARROW);
    type.hbrBackground = CreateSolidBrush(content_background);
    if (!type.hbrBackground) throw std::runtime_error("无法创建应用窗口背景");
    // A registered window class owns its background brush.
    if (!RegisterClassW(&type)) {
        DeleteObject(type.hbrBackground);
        throw std::runtime_error("无法注册应用窗口");
    }
    taskbar_created_ = RegisterWindowMessageW(L"TaskbarCreated");
    const auto startup_state = create_main();
    if (!app_.smoke) {
        if (taskbar_created_) {
            // Explorer may run at a lower integrity level than the desktop host.
            ChangeWindowMessageFilterEx(main_.handle, taskbar_created_, MSGFLT_ALLOW, nullptr);
        }
        tray_ = std::make_unique<Tray>(main_.handle, tray_message);
        if (!tray_->show()) app_.diagnostic("Windows 未能注册托盘图标");
        configure_hotkeys();
    }
    configure(app_.command("app.get", Json::object(), main_.handle).at("settings"));
    if (!app_.smoke) {
        ShowWindow(main_.handle, startup_state);
        // The launcher can override the first ShowWindow call via STARTUPINFO.
        if (startup_state == SW_SHOWMAXIMIZED && !IsZoomed(main_.handle)) ShowWindow(main_.handle, startup_state);
        main_window_layout_.begin_tracking();
    }
    SetTimer(main_.handle, event_timer, 60, nullptr);
    if (app_.smoke) SetTimer(main_.handle, smoke_timer, 15000, nullptr);
    MSG message{};
    while (GetMessageW(&message, nullptr, 0, 0) > 0) {
        TranslateMessage(&message);
        DispatchMessageW(&message);
    }
    coordinate_capture_.discard();
    hotkeys_.reset();
    app_.stop();
    return failed_ ? 1 : static_cast<int>(message.wParam);
}

void Shell::configure_hotkeys() {
    hotkeys_ = std::make_unique<Hotkeys>([this](const std::string& key, std::string_view phase) {
        queue_key_event({{"action", key}, {"phase", phase}});
    }, [this](std::string_view session, std::string_view shortcut, std::string_view error) {
        queue_key_event({{"capture", {{"session", session}, {"shortcut", shortcut}, {"error", error}}}});
    }, app_.diagnostic);
}

void Shell::queue_key_event(Json event) {
    {
        std::lock_guard lock(key_mutex_);
        if (key_events_.size() >= 256) {
            key_events_.clear();
            key_events_.push_back({{"action", "stop"}, {"phase", "toggle"}});
        }
        key_events_.push_back(std::move(event));
    }
    PostMessageW(main_.handle, hotkey_message, 0, 0);
}

void Shell::configure(Json settings) {
    const auto previous = std::exchange(settings_, std::move(settings));
    const bool topmost = flag(settings_, "window_topmost");
    if (previous.empty() || topmost != flag(previous, "window_topmost")) {
        SetWindowPos(main_.handle, topmost ? HWND_TOPMOST : HWND_NOTOPMOST,
            0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE);
    }
    if (hotkeys_) hotkeys_->configure(settings_, previous);
    if (app_.smoke) return;
    const bool enabled = flag(settings_, "show_task_panel", true);
    const bool create_panel = enabled && !panel_.handle;
    if (create_panel) {
        create(panel_, integer(settings_, "task_panel_x", 10), integer(settings_, "task_panel_y", 10), 340, 250);
    }
    const int transparency = integer(settings_, "task_panel_transparency");
    if (panel_.handle && (create_panel || transparency != integer(previous, "task_panel_transparency")) &&
        !apply_panel_transparency(panel_.handle, transparency)) {
        app_.diagnostic("Windows 未能设置浮动任务面板透明度");
    }
    set_panel_visible(enabled && !coordinate_capture_.active());
}

Json Shell::update_settings(const Json& changes) {
    auto settings = app_.command("config.updateSettings", {{"changes", changes}}, main_.handle);
    configure(settings);
    return settings;
}

void Shell::set_panel_visible(bool show) {
    if (!panel_.handle) return;
    if ((IsWindowVisible(panel_.handle) != FALSE) != show) {
        ShowWindow(panel_.handle, show ? SW_SHOWNOACTIVATE : SW_HIDE);
    }
    panel_.browser.visible(show);
}

void Shell::destroy_panel() {
    if (!panel_.handle) return;
    DestroyWindow(panel_.handle);
    panel_.handle = nullptr;
}

void Shell::remember_close(bool to_tray) {
    update_settings({{"prompt_on_close", false}, {"minimize_to_tray_on_close", to_tray}});
}

void Shell::hide(bool remember) {
    if (hidden_) return;
    if (!tray_ || !tray_->show()) throw std::runtime_error("Windows 未能注册托盘图标");
    if (remember) remember_close(true);
    main_window_layout_.flush();
    trade_auth_.cancel_login();
    trade_login_.close();
    trade_login_closed_ = true;
    hidden_ = true;
    hide_main();
}

void Shell::hide_main() {
    main_.browser.visible(false);
    ShowWindow(main_.handle, SW_HIDE);
}

void Shell::restore() {
    if (coordinate_capture_.active()) { finish_coordinate_capture(); return; }
    const bool was_hidden = hidden_;
    hidden_ = false;
    const bool minimized = IsIconic(main_.handle);
    if (was_hidden || minimized) ShowWindow(main_.handle, minimized ? SW_RESTORE : SW_SHOW);
    if (was_hidden) main_.browser.visible(true);
    SetForegroundWindow(main_.handle);
}

void Shell::enter_coordinate_capture(std::string_view session) {
    hotkeys_->begin_coordinate_capture(session);
    {
        std::lock_guard lock(key_mutex_);
        std::erase_if(key_events_, [](const Json& event) {
            const auto action = text(event, "action");
            return !action.empty() && action != "stop" && action != Hotkeys::cancel_coordinate_action;
        });
    }
    coordinate_overlay_.show(main_.handle, coordinate_capture_message);
    capture_windows_hidden_ = true;
    hide_main();
    set_panel_visible(false);
}

void Shell::leave_coordinate_capture(bool restore) {
    coordinate_overlay_.close();
    if (hotkeys_) hotkeys_->end_coordinate_capture();
    const bool windows_hidden = std::exchange(capture_windows_hidden_, false);
    if (!restore || !windows_hidden || !IsWindow(main_.handle)) return;
    ShowWindow(main_.handle, SW_SHOW);
    main_.browser.visible(true);
    set_panel_visible(flag(settings_, "show_task_panel", true));
    SetForegroundWindow(main_.handle);
}

void Shell::finish_coordinate_capture(std::optional<ScreenPoint> point, std::string_view error) {
    auto result = coordinate_capture_.finish(point, error);
    if (!result.is_null()) main_.browser.send({{"v", 1}, {"event", "shell.coordinateCapture"}, {"data", std::move(result)}});
}

void Shell::dispatch_coordinate_capture() {
    if (auto result = coordinate_overlay_.take_result()) finish_coordinate_capture(result->point, result->error);
}

Json Shell::coordinate_capture_command(Window& origin, std::string_view method, const Json& params) {
    const auto session = text(params, "session");
    if (origin.panel || !hotkeys_ || session.empty() || session.size() > 128) {
        throw std::runtime_error("坐标采集请求无效");
    }
    if (method == "shell.coordinateCapture.cancel") {
        if (coordinate_capture_.matches(session)) finish_coordinate_capture();
        return Json::object();
    }
    if (coordinate_capture_.active()) throw std::runtime_error("已有坐标正在采集");
    if (hidden_ || !IsWindowVisible(main_.handle) || IsIconic(main_.handle)) {
        throw std::runtime_error("请先打开主窗口，再采集坐标");
    }
    coordinate_capture_.start({session, text(params, "expectedResolution"), text(params, "itemName")});
    return Json::object();
}

void Shell::edit_task_from_panel(const Json& params) {
    const auto id = text(params, "id");
    const auto state = app_.command("app.get", Json::object(), main_.handle);
    if (id.empty() || !member(member(state, "reforge"), "tasks").contains(id)) {
        throw std::runtime_error("任务不存在或已删除");
    }
    if (!main_.browser.ready()) throw std::runtime_error("主窗口正在载入，请稍后重试");
    restore();
    main_.browser.send({{"v", 1}, {"event", "shell.taskEditRequested"}, {"data", id}});
}

void Shell::close(bool panel) {
    if (!panel) { request_close(false); return; }
    update_settings({{"show_task_panel", false}});
}

void Shell::request_close(bool from_tray) {
    finish_coordinate_capture();
    if (main_.browser.ready()) {
        main_.browser.send({{"v", 1}, {"event", "shell.closeRequested"}, {"data", {{"fromTray", from_tray}}}});
    } else {
        PostMessageW(main_.handle, exit_message, 0, 0);
    }
}

void Shell::failure(const std::string& error) {
    if (failed_) return;
    failed_ = true;
    coordinate_capture_.discard();
    app_.diagnostic(error);
    app_.stop();
    if (!app_.smoke) {
        const auto message = wide(error + "\n\n是否打开微软 WebView2 运行时下载页面？");
        if (MessageBoxW(main_.handle, message.c_str(), title, MB_ICONERROR | MB_YESNO) == IDYES) {
            ShellExecuteW(nullptr, L"open", L"https://developer.microsoft.com/microsoft-edge/webview2/", nullptr, nullptr, SW_SHOWNORMAL);
        }
    }
    PostMessageW(main_.handle, exit_message, 0, 0);
}

Json Shell::command(Window& origin, std::string_view method, const Json& params) {
    if (method == "hotkey.trigger") throw std::runtime_error("快捷键命令只能由 Windows 宿主触发");
    if (method.starts_with("trade.auth.")) return trade_auth_command(origin, method, params);
    if (method == "shell.coordinateCapture.start" || method == "shell.coordinateCapture.cancel") {
        return coordinate_capture_command(origin, method, params);
    }
    if (coordinate_capture_.active() && (method == "task.start" || method == "task.startTiming" || method == "shell.hide")) {
        throw std::runtime_error("请先完成坐标采集");
    }
    if (method == "shell.hotkeyCapture.start" || method == "shell.hotkeyCapture.cancel") {
        const auto session = text(params, "session");
        if (origin.panel || !hotkeys_ || session.empty() || session.size() > 128) {
            throw std::runtime_error("快捷键采集请求无效");
        }
        if (method == "shell.hotkeyCapture.start") hotkeys_->begin_capture(main_.handle, session);
        else hotkeys_->cancel_capture(session);
        return Json::object();
    }
    if (method == "shell.editTask") {
        if (!origin.panel) throw std::runtime_error("该命令仅供浮动任务面板使用");
        edit_task_from_panel(params);
        return Json::object();
    }
    if (method == "shell.hide") { hide(flag(params, "remember")); return Json::object(); }
    if (method == "shell.restore") { restore(); return Json::object(); }
    if (method == "shell.exit") {
        if (flag(params, "remember")) remember_close(false);
        PostMessageW(main_.handle, exit_message, 0, 0);
        return Json::object();
    }
    if (method == "config.updateSettings") return update_settings(member(params, "changes"));
    auto result = app_.command(method, params, origin.handle);
    if (method == "config.importLegacy") {
        configure(app_.command("app.get", Json::object(), main_.handle).at("settings"));
    }
    if (app_.smoke && method == "app.ready" && !origin.panel) {
        app_.diagnostic("WebView2 page and bridge ready");
        PostMessageW(main_.handle, exit_message, 0, 0);
    }
    return result;
}

void Shell::dispatch() {
    if (dispatching_) return;
    dispatching_ = true;
    struct Guard { bool& active; ~Guard() { active = false; } } guard{dispatching_};
    while (!requests_.empty()) {
        auto [origin, request] = std::move(requests_.front());
        requests_.pop_front();
        const auto id = text(request, "id");
        if (integer(request, "v") != 1 || id.empty() || id.size() > 128) continue;
        Json response = {{"v", 1}, {"id", id}};
        try {
            const auto& params = member(request, "params");
            if (!params.is_null() && !params.is_object()) throw std::runtime_error("命令参数无效");
            response["result"] = command(*origin, text(request, "method"), params);
        } catch (const std::exception& error) {
            response["error"] = {{"message", error.what()}};
        }
        origin->browser.send(response);
    }
}

void Shell::forward_events() {
    for (auto event : app_.take_events()) {
        event["v"] = 1;
        main_.browser.send(event);
        if (panel_.handle) panel_.browser.send(event);
    }
}

Json Shell::trade_auth_command(Window& origin, std::string_view method, const Json& params) {
    if (origin.panel || app_.smoke) throw std::runtime_error("请从主窗口打开查价器。");
    if (method == "trade.auth.get") return trade_auth_.get();
    if (method == "trade.auth.openLogin") {
        trade_auth_.begin_login();
        trade_login_closed_ = false;
        try {
            trade_login_.open(main_.handle, app_.directory, app_.profile, [this](std::string_view value) {
                trade_login_closed_ = !trade_auth_.login_cookie(value);
                trade_auth_changed_ = true;
            }, [this](std::string_view reason) {
                trade_auth_.cancel_login(reason);
                trade_login_closed_ = true;
            });
        } catch (const std::exception& error) { trade_auth_.cancel_login(error.what()); }
    } else if (method == "trade.auth.submit") trade_auth_.submit(text(params, "sessionId"));
    else if (method == "trade.auth.verify") trade_auth_.verify();
    else if (method == "trade.auth.clear") {
        trade_login_.close();
        trade_auth_.clear();
    } else throw std::runtime_error("未知的查价器命令。");
    return trade_auth_.snapshot();
}

void Shell::forward_trade_auth() {
    const auto updated = trade_auth_.poll();
    const bool closed = std::exchange(trade_login_closed_, false);
    const bool changed = std::exchange(trade_auth_changed_, false);
    if (closed || updated == TradeAuth::Update::login_finished) trade_login_.close();
    if (closed || changed || updated != TradeAuth::Update::none) {
        main_.browser.send({{"v", 1}, {"event", "trade.auth.changed"}, {"data", trade_auth_.snapshot()}});
    }
}

void Shell::dispatch_hotkeys() {
    std::deque<Json> actions;
    {
        std::lock_guard lock(key_mutex_);
        actions.swap(key_events_);
    }
    for (const auto& event : actions) {
        if (event.contains("capture")) {
            main_.browser.send({{"v", 1}, {"event", "shell.hotkeyCapture"}, {"data", event.at("capture")}});
            continue;
        }
        const auto action = text(event, "action");
        if (action == Hotkeys::cancel_coordinate_action) {
            if (coordinate_capture_.matches(text(event, "phase"))) finish_coordinate_capture();
            continue;
        }
        if (coordinate_capture_.active() && action != "stop") continue;
        try { app_.command("hotkey.trigger", event, main_.handle); }
        catch (const std::exception& error) {
            main_.browser.send({{"v", 1}, {"event", "log.batch"}, {"data", {{"messages", Json::array({error.what()})}}}});
        }
    }
}

LRESULT Shell::message(Window& window, UINT id, WPARAM wparam, LPARAM lparam) {
    if (id == WM_CLOSE) { close(window.panel); return 0; }
    if (id == WM_SIZE) {
        window.browser.resize(window.handle);
        if (!window.panel) main_window_layout_.resized(wparam);
        return 0;
    }
    if (id == WM_ACTIVATE && !window.panel && LOWORD(wparam) == WA_INACTIVE && hotkeys_) {
        hotkeys_->cancel_capture();
    }
    if (id == WM_GETMINMAXINFO && !window.panel) {
        auto* info = reinterpret_cast<MINMAXINFO*>(lparam);
        const auto area = work_area(MonitorFromWindow(window.handle, MONITOR_DEFAULTTONEAREST));
        info->ptMinTrackSize = IsRectEmpty(&area) ? POINT{MainWindowLayout::minimum_width, MainWindowLayout::minimum_height}
            : POINT{std::min<LONG>(MainWindowLayout::minimum_width, area.right - area.left),
                    std::min<LONG>(MainWindowLayout::minimum_height, area.bottom - area.top)};
        return 0;
    }
    if (id == WM_DPICHANGED && !window.panel) {
        const auto* bounds = reinterpret_cast<const RECT*>(lparam);
        SetWindowPos(window.handle, nullptr, bounds->left, bounds->top, bounds->right - bounds->left,
            bounds->bottom - bounds->top, SWP_NOZORDER | SWP_NOACTIVATE);
        return 0;
    }
    if (id == WM_SETTINGCHANGE && wparam == SPI_SETHIGHCONTRAST && !window.panel) style_caption(window.handle);
    if (id == WM_EXITSIZEMOVE && window.panel) {
        RECT bounds{};
        if (GetWindowRect(window.handle, &bounds)) {
            update_settings({{"task_panel_x", bounds.left}, {"task_panel_y", bounds.top}});
        }
        return 0;
    }
    if (id == dispatch_message) { dispatch(); return 0; }
    if (id == hotkey_message) { dispatch_hotkeys(); return 0; }
    if (id == coordinate_capture_message) { dispatch_coordinate_capture(); return 0; }
    if (id == WM_DISPLAYCHANGE && !window.panel && coordinate_capture_.active()) {
        finish_coordinate_capture({}, "显示器设置已变化，请重新采集坐标");
        return 0;
    }
    if (id == exit_message) { DestroyWindow(main_.handle); return 0; }
    if (id == WM_TIMER && wparam == event_timer) {
        dispatch_coordinate_capture();
        forward_events();
        forward_trade_auth();
        return 0;
    }
    if (id == WM_TIMER && wparam == smoke_timer) { failure("WebView2 smoke handshake timed out"); return 0; }
    if (id == WM_TIMER && wparam == window_size_timer && !window.panel) { main_window_layout_.flush(); return 0; }
    if (id == WM_ENDSESSION && wparam && !window.panel) main_window_layout_.flush();
    if (id == tray_message && !window.panel && tray_) {
        const auto action = tray_->handle(lparam);
        if (action == Tray::Action::restore) restore();
        if (action == Tray::Action::quit) request_close(true);
        return 0;
    }
    if (id && id == taskbar_created_ && !window.panel && tray_) {
        tray_->remove();
        if (!tray_->show() && hidden_) restore();
        return 0;
    }
    if (id == WM_DESTROY && !window.panel) {
        trade_login_.close();
        coordinate_capture_.discard();
        destroy_panel();
        main_window_layout_.flush();
        KillTimer(window.handle, event_timer);
        KillTimer(window.handle, smoke_timer);
        if (tray_) tray_->remove();
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(window.handle, id, wparam, lparam);
}

}

int run_desktop(HINSTANCE instance, DesktopApp app) {
    const auto result = CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);
    if (FAILED(result)) throw std::runtime_error("无法初始化 Windows COM");
    struct Uninitialize { ~Uninitialize() { CoUninitialize(); } } uninitialize;
    Shell shell(instance, std::move(app));
    return shell.run();
}

}
