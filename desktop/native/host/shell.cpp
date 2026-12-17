#include "host.hpp"
#include "appearance.hpp"
#include "browser.hpp"
#include "camera_commands.hpp"
#include "coordinate_overlay.hpp"
#include "hotkeys.hpp"
#include "shortcut_queue.hpp"
#include "panel_access.hpp"
#include "main_window_layout.hpp"
#include "resource_index_reader.hpp"
#include "trade_auth.hpp"
#include "trade_login.hpp"
#include "trade_lookup.hpp"
#include "trade_price_window.hpp"
#include "tray.hpp"
#include "../trade_settings.hpp"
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
    struct TradeLookupRecovery {
        TradeLookupRequest request;
        Json failure;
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
    void start_item_lookup(ItemLookupMode mode, std::stop_token interrupt);
    void search_trade(const Json& params);
    void start_trade_request(TradeLookupRequest request);
    void forward_trade_lookup();
    bool recover_trade_lookup(TradeLookupUpdate& update);
    void resume_trade_lookup();
    void cancel_trade_lookup(TradePriceWindow::Focus focus = TradePriceWindow::Focus::preserve);
    void start_trade_browser(TradeLoginWindow::Mode mode);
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
    void finish_coordinate_capture(std::optional<ScreenPoint> point = {}, std::string_view error = {},
                                   std::optional<ScreenPoint> anchor = {});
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
    ShortcutQueue shortcuts_;
    std::unique_ptr<Hotkeys> hotkeys_;
    CoordinateOverlay coordinate_overlay_;
    CoordinateCapture coordinate_capture_;
    ResourceIndexReader resource_index_reader_;
    CameraCommands camera_commands_;
    TradeAuth trade_auth_{windows_trade_auth(app_.profile)};
    TradeLoginWindow trade_login_;
    TradeLookup trade_lookup_{request_trade};
    std::optional<TradeLookupRecovery> trade_lookup_recovery_;
    TradePriceWindow trade_price_window_{instance_, app_, {
        [this](auto focus) { cancel_trade_lookup(focus); },
        [this](const Json& params) { search_trade(params); },
        [this] { start_trade_request(MoreTradeListings{}); },
        [this](TradeMouseWatch watch) { if (hotkeys_) hotkeys_->watch_trade_window(watch); },
    }};
    bool trade_login_closed_ = false;
    bool trade_auth_changed_ = false;
    std::deque<std::pair<Window*, Json>> requests_;
    Json settings_ = Json::object();
    Json panel_window_ = nullptr;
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
    window.browser.open(hwnd, app_.directory, app_.profile, window.panel ? Browser::Page::task_panel : Browser::Page::main,
        [this, &window](Json request) {
            if (requests_.size() >= 128) {
                const auto id = text(request, "id");
                if (!id.empty() && id.size() <= 128)
                    window.browser.send({{"v", 1}, {"id", id}, {"error", {{"message", "应用请求队列已满，请稍后重试。"}}}});
                return;
            }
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
    configure(app_.command("config.get", {{"document", "settings"}}, main_.handle).at("value"));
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
    app_.stop(StopScope::all);
    return failed_ ? 1 : static_cast<int>(message.wParam);
}

void Shell::configure_hotkeys() {
    hotkeys_ = std::make_unique<Hotkeys>([this](const std::string& key, std::string_view phase) {
        queue_key_event({{"action", key}, {"phase", phase}});
    }, [this](std::string_view session, std::string_view shortcut, std::string_view error) {
        queue_key_event({{"capture", {{"session", session}, {"shortcut", shortcut}, {"error", error}}}});
    }, app_.diagnostic, app_.cached_game_at_cursor);
}

void Shell::queue_key_event(Json event) {
    shortcuts_.push(std::move(event));
    PostMessageW(main_.handle, hotkey_message, 0, 0);
}

void Shell::configure(Json settings) {
    const auto previous = std::exchange(settings_, std::move(settings));
    const bool topmost = flag(settings_, "window_topmost");
    if (previous.empty() || topmost != flag(previous, "window_topmost")) {
        SetWindowPos(main_.handle, topmost ? HWND_TOPMOST : HWND_NOTOPMOST,
            0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE);
    }
    if (hotkeys_) {
        hotkeys_->configure(settings_, previous);
        if (main_.browser.ready()) {
            main_.browser.send({{"v", 1}, {"event", "trade.shortcut.changed"}, {"data", hotkeys_->trade_warning()}});
        }
    }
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
    Hotkeys::validate_changes(settings_, changes);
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
    if (trade_auth_.interactive_login()) {
        trade_auth_.cancel_login();
        trade_login_.close();
        trade_login_closed_ = true;
    }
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
    cancel_trade_lookup();
    hotkeys_->begin_coordinate_capture(session);
    shortcuts_.cancel();
    coordinate_overlay_.show(main_.handle, coordinate_capture_message, coordinate_capture_.rectangle());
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

void Shell::finish_coordinate_capture(std::optional<ScreenPoint> point, std::string_view error, std::optional<ScreenPoint> anchor) {
    auto result = coordinate_capture_.finish(point, error, anchor);
    if (!result.is_null()) main_.browser.send({{"v", 1}, {"event", "shell.coordinateCapture"}, {"data", std::move(result)}});
}

void Shell::dispatch_coordinate_capture() {
    if (auto result = coordinate_overlay_.take_result()) finish_coordinate_capture(result->point, result->error, result->anchor);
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
    if (trade_lookup_.capturing()) throw std::runtime_error("正在读取物品，请稍后采集坐标");
    if (hidden_ || !IsWindowVisible(main_.handle) || IsIconic(main_.handle)) {
        throw std::runtime_error("请先打开主窗口，再采集坐标");
    }
    coordinate_capture_.start({session, text(params, "expectedResolution"), text(params, "itemName"), flag(params, "rectangle")});
    return Json::object();
}

void Shell::edit_task_from_panel(const Json& params) {
    const auto id = text(params, "id");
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
    app_.stop(StopScope::all);
    if (!app_.smoke) {
        const auto message = wide(error + "\n\n是否打开微软 WebView2 运行时下载页面？");
        if (MessageBoxW(main_.handle, message.c_str(), title, MB_ICONERROR | MB_YESNO) == IDYES) {
            ShellExecuteW(nullptr, L"open", L"https://developer.microsoft.com/microsoft-edge/webview2/", nullptr, nullptr, SW_SHOWNORMAL);
        }
    }
    PostMessageW(main_.handle, exit_message, 0, 0);
}

Json Shell::command(Window& origin, std::string_view method, const Json& params) {
    if (origin.panel) {
        if (!panel::allowed(method, params)) throw std::runtime_error("浮动面板无权调用该命令");
        if (method == "app.get") return app_.command("panel.get", Json::object(), origin.handle);
        if (method == "task.select" || method == "shell.editTask" || method == "task.stop")
            app_.command("panel.validate", params, origin.handle);
    }
    if (method == "task.stopAll") shortcuts_.cancel();
    if (method.starts_with("resources.")) {
        constexpr std::string_view camera = "resources.optimization.";
        if (method.starts_with(camera)) {
            return camera_commands_.command(method.substr(camera.size()), params,
                resource_index_reader_.directory_for(text(params, "indexId")), origin.browser);
        }
        return resource_index_reader_.command(origin.handle, method, params, text(settings_, "game_resource_directory"));
    }
    if (method.starts_with("trade.auth.")) return trade_auth_command(origin, method, params);
    if (method == "trade.shortcut.get" && !origin.panel) return hotkeys_ ? hotkeys_->trade_warning() : std::string{};
    if (method == "shell.coordinateCapture.start" || method == "shell.coordinateCapture.cancel") {
        return coordinate_capture_command(origin, method, params);
    }
    if (coordinate_capture_.active() && method == "shell.hide") {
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
    if (method == "app.get") result["shortcutsAvailable"] = hotkeys_ && hotkeys_->available();
    if (method == "app.ready" && !origin.panel) {
        if (app_.smoke) {
            app_.diagnostic("WebView2 page and bridge ready");
            PostMessageW(main_.handle, exit_message, 0, 0);
        } else {
            trade_auth_.get();
            trade_auth_changed_ = true;
        }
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
        if (!panel_.handle) continue;
        auto filtered = panel::event(event);
        if (filtered.is_null()) continue;
        if (text(filtered, "event") == "task.selection")
            filtered["data"] = app_.command("panel.selection", Json::object(), panel_.handle);
        if (text(filtered, "event") == "window.status") {
            if (panel_window_ == filtered.at("data")) continue;
            panel_window_ = filtered.at("data");
        }
        panel_.browser.send(filtered);
    }
}

Json Shell::trade_auth_command(Window& origin, std::string_view method, const Json& params) {
    if (origin.panel || app_.smoke) throw std::runtime_error("请从主窗口打开查价器。");
    if (method == "trade.auth.get") return trade_auth_.get();
    if (method == "trade.auth.openLogin") {
        const bool fresh = trade_auth_.begin_login();
        cancel_trade_lookup();
        start_trade_browser(fresh ? TradeLoginWindow::Mode::switch_account : TradeLoginWindow::Mode::sign_in);
    } else if (method == "trade.auth.submit") {
        trade_auth_.submit(text(params, "sessionId"));
        cancel_trade_lookup();
    } else if (method == "trade.auth.verify") {
        trade_auth_.verify();
        if (trade_lookup_.busy()) cancel_trade_lookup();
    } else if (method == "trade.auth.clear") {
        cancel_trade_lookup();
        if (trade_auth_.clear()) start_trade_browser(TradeLoginWindow::Mode::clear);
        else trade_login_.close();
    } else throw std::runtime_error("未知的查价器命令。");
    trade_auth_changed_ = true;
    return trade_auth_.snapshot();
}

void Shell::start_trade_browser(TradeLoginWindow::Mode mode) {
    trade_login_closed_ = false;
    const auto closed = [this, mode](std::string_view reason) {
        if (mode == TradeLoginWindow::Mode::clear) trade_auth_.finish_clear(reason);
        else trade_auth_.cancel_login(reason);
        trade_login_closed_ = true;
    };
    try {
        trade_login_.open(main_.handle, app_.directory, app_.profile, mode, trade_auth_.browser_session(),
            [this](std::string_view value) {
                trade_login_closed_ = !trade_auth_.login_cookie(value);
                trade_auth_changed_ = true;
            }, closed);
    } catch (const std::exception& error) { closed(error.what()); }
}

void Shell::forward_trade_auth() {
    trade_login_.poll();
    const auto updated = trade_auth_.poll();
    const bool closed = std::exchange(trade_login_closed_, false);
    const bool changed = std::exchange(trade_auth_changed_, false);
    if (closed || updated == TradeAuth::Update::login_finished) trade_login_.close();
    if (updated == TradeAuth::Update::restore_browser) start_trade_browser(TradeLoginWindow::Mode::restore);
    if (closed || updated == TradeAuth::Update::login_finished) resume_trade_lookup();
    if (closed || changed || updated != TradeAuth::Update::none) {
        main_.browser.send({{"v", 1}, {"event", "trade.auth.changed"}, {"data", trade_auth_.snapshot()}});
    }
}

void Shell::start_item_lookup(ItemLookupMode mode, std::stop_token interrupt) {
    if (trade_lookup_.busy() || trade_lookup_recovery_) return;
    const auto target = app_.trade_target();
    if (!target) return;
    if (coordinate_capture_.active()) {
        app_.diagnostic("请先完成坐标采集，再查询物品。");
        return;
    }
    trade_price_window_.anchor(*target);
    trade_lookup_.capture([this, target = *target, interrupt](std::stop_token stop) {
        std::stop_source cancellation;
        std::stop_callback emergency(interrupt, [&] { cancellation.request_stop(); });
        std::stop_callback shutdown(stop, [&] { cancellation.request_stop(); });
        return app_.copy_trade_item(target, cancellation.get_token());
    }, mode);
}

void Shell::search_trade(const Json& params) {
    start_trade_request(trade_lookup_.prepare_search(text(settings_, trade_league_setting, permanent_trade_league), params));
}

void Shell::start_trade_request(TradeLookupRequest request) {
    if (trade_lookup_recovery_) throw std::runtime_error("正在恢复交易站登录，请稍候。");
    if (trade_lookup_.busy()) throw std::runtime_error("请等待当前查价操作完成。");
    auto session = trade_auth_.current_session();
    if (!session) throw std::runtime_error("请先登录国服交易站，或等待登录验证完成。");
    trade_lookup_.search(std::move(request), std::move(*session));
}

void Shell::cancel_trade_lookup(TradePriceWindow::Focus focus) {
    trade_lookup_recovery_.reset();
    trade_lookup_.cancel();
    trade_price_window_.hide(focus);
}

void Shell::forward_trade_lookup() {
    trade_price_window_.poll();
    for (auto& update : trade_lookup_.take_updates()) {
        if (update.rejected_session && recover_trade_lookup(update)) continue;
        if (update.state.is_null()) {
            if (update.complete) trade_price_window_.hide();
            continue;
        }
        trade_price_window_.update(std::move(update.state));
    }
}

bool Shell::recover_trade_lookup(TradeLookupUpdate& update) {
    const auto auth = trade_auth_.reject_session(*update.rejected_session, update.retry.has_value());
    if (auth != TradeAuth::Update::none) trade_auth_changed_ = true;
    if (auth != TradeAuth::Update::restore_browser) return false;
    const auto* search = std::get_if<TradeSearch>(&*update.retry);
    const Json restoring = search ? Json{{"status", "restoring"}, {"item", search->item}} : Json{{"status", "restoringMore"}};
    trade_lookup_recovery_ = TradeLookupRecovery{std::move(*update.retry), std::move(update.state)};
    trade_price_window_.update(restoring);
    start_trade_browser(TradeLoginWindow::Mode::restore);
    return true;
}

void Shell::resume_trade_lookup() {
    if (!trade_lookup_recovery_) return;
    auto recovery = std::exchange(trade_lookup_recovery_, std::nullopt);
    auto session = trade_auth_.current_session();
    if (!session) {
        trade_price_window_.update(std::move(recovery->failure));
        return;
    }
    const bool more = std::holds_alternative<MoreTradeListings>(recovery->request);
    try { trade_lookup_.search(std::move(recovery->request), std::move(*session), false); }
    catch (const std::exception& error) { trade_lookup_.report(error.what(), more); }
}

void Shell::dispatch_hotkeys() {
    for (const auto& [event, interrupt, scope] : shortcuts_.take()) {
        if (interrupt.stop_requested()) continue;
        if (event.contains("capture")) {
            main_.browser.send({{"v", 1}, {"event", "shell.hotkeyCapture"}, {"data", event.at("capture")}});
            continue;
        }
        const auto action = text(event, "action");
        if (action == ShortcutQueue::cancel_coordinate_action) {
            if (coordinate_capture_.matches(text(event, "phase"))) finish_coordinate_capture();
            continue;
        }
        if (coordinate_capture_.active() && action != "stop" && action != Hotkeys::trade_action) continue;
        try {
            if (action == "stop") {
                app_.stop(scope);
                cancel_trade_lookup(TradePriceWindow::Focus::return_to_game);
                if (hotkeys_ && !hotkeys_->available()) {
                    app_.diagnostic("全局快捷键监听已终止，请重启程序");
                    main_.browser.send({{"v", 1}, {"event", "shell.shortcutsUnavailable"}, {"data", nullptr}});
                }
                continue;
            }
            if (!hotkeys_ || !hotkeys_->available()) continue;
            if (action == Hotkeys::trade_action || action == Hotkeys::map_analysis_action) {
                const auto mode = action == Hotkeys::map_analysis_action ? ItemLookupMode::map_analysis : ItemLookupMode::trade;
                start_item_lookup(mode, interrupt);
                continue;
            }
            if (trade_price_window_.focused() && action != Hotkeys::toggle_window_action) continue;
            if (action != Hotkeys::toggle_window_action) app_.hotkey(event, interrupt);
            else if (hidden_ || IsIconic(main_.handle)) restore();
            else hide(false);
        } catch (const std::exception& error) {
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
        forward_trade_lookup();
        resource_index_reader_.forward(
            [this](auto data, const Json& metadata) { main_.browser.send_read_only_buffer(data, metadata); },
            [this](const Json& message) { main_.browser.send(message); });
        camera_commands_.forward(main_.browser);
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
        cancel_trade_lookup();
        trade_price_window_.close();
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
