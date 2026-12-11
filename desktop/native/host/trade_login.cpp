#include "trade_login.hpp"
#include "webview_support.hpp"
#include "../win_text.hpp"

#include <winhttp.h>
#include <chrono>
#include <optional>
#include <utility>

namespace poe {
using namespace webview;
namespace {

constexpr auto trade_url = L"https://poe.game.qq.com/trade";
constexpr auto cookie_uri = L"https://poe.game.qq.com/api/trade/ignore";
constexpr auto window_class = L"PoeDesktopTradeLogin";
constexpr auto background_timeout = std::chrono::seconds(15);
constexpr auto cookie_check_interval = std::chrono::milliseconds(500);
using LoginClock = std::chrono::steady_clock;

std::wstring_view uri_part(const wchar_t* value, DWORD length) {
    return length ? std::wstring_view(value, length) : std::wstring_view{};
}

bool host_is(std::wstring_view host, std::wstring_view expected) {
    return CompareStringOrdinal(host.data(), static_cast<int>(host.size()), expected.data(),
                                static_cast<int>(expected.size()), TRUE) == CSTR_EQUAL;
}

bool login_uri(const wchar_t* uri, bool popup, bool trade_page = false) {
    if (!uri) return false;
    if (popup && !trade_page && std::wstring_view(uri) == L"about:blank") return true;
    URL_COMPONENTS parts{};
    parts.dwStructSize = sizeof(parts);
    parts.dwHostNameLength = parts.dwUrlPathLength = parts.dwUserNameLength = parts.dwPasswordLength = DWORD(-1);
    parts.dwExtraInfoLength = DWORD(-1);
    if (!WinHttpCrackUrl(uri, 0, 0, &parts) || parts.nScheme != INTERNET_SCHEME_HTTPS ||
        parts.nPort != INTERNET_DEFAULT_HTTPS_PORT || parts.dwUserNameLength || parts.dwPasswordLength) return false;
    const auto host = uri_part(parts.lpszHostName, parts.dwHostNameLength);
    const auto path = uri_part(parts.lpszUrlPath, parts.dwUrlPathLength);
    if (trade_page) return host_is(host, L"poe.game.qq.com") && (path == L"/trade" || path.starts_with(L"/trade/"));
    return host_is(host, L"poe.game.qq.com") || host_is(host, L"graph.qq.com") ||
        host_is(host, L"open.weixin.qq.com") || host_is(host, L"xui.ptlogin2.qq.com") ||
        host_is(host, L"ssl.ptlogin2.qq.com");
}

struct LoginView : std::enable_shared_from_this<LoginView> {
    HWND window = nullptr;
    Com<ICoreWebView2Controller> controller;
    Com<ICoreWebView2> web;
    std::function<void()> on_close;

    ~LoginView() { close(); }
    void open(HWND owner, bool popup, bool visible);
    void attach(ICoreWebView2Controller* value, bool visible);
    void resize();
    void close();
    static LRESULT CALLBACK procedure(HWND window, UINT message, WPARAM wparam, LPARAM lparam);
};

LRESULT CALLBACK LoginView::procedure(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    if (message == WM_NCCREATE) {
        const auto* create = reinterpret_cast<CREATESTRUCTW*>(lparam);
        auto* view = static_cast<LoginView*>(create->lpCreateParams);
        SetWindowLongPtrW(window, GWLP_USERDATA, reinterpret_cast<LONG_PTR>(view));
    }
    auto* view = reinterpret_cast<LoginView*>(GetWindowLongPtrW(window, GWLP_USERDATA));
    if (view && message == WM_NCDESTROY) {
        view->window = nullptr;
        SetWindowLongPtrW(window, GWLP_USERDATA, 0);
    }
    if (view && message == WM_CLOSE) {
        if (const auto keep_alive = view->weak_from_this().lock()) keep_alive->on_close();
        return 0;
    }
    if (view && message == WM_SIZE) view->resize();
    return DefWindowProcW(window, message, wparam, lparam);
}

void LoginView::open(HWND owner, bool popup, bool visible) {
    const auto instance = GetModuleHandleW(nullptr);
    static const auto registered = [instance] {
        WNDCLASSW type{};
        type.hInstance = instance;
        type.lpfnWndProc = procedure;
        type.lpszClassName = window_class;
        type.hCursor = LoadCursorW(nullptr, IDC_ARROW);
        type.hbrBackground = reinterpret_cast<HBRUSH>(COLOR_WINDOW + 1);
        return RegisterClassW(&type);
    }();
    if (!registered) throw std::runtime_error("无法注册国服登录窗口");
    window = CreateWindowExW(0, window_class, L"流放之路国服交易站登录",
        WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN, CW_USEDEFAULT, CW_USEDEFAULT,
        popup ? 720 : 960, popup ? 620 : 740, owner, nullptr, instance, this);
    if (!window) throw std::runtime_error("无法打开国服登录窗口");
    if (visible) ShowWindow(window, SW_SHOWNORMAL);
}

void LoginView::attach(ICoreWebView2Controller* value, bool visible) {
    if (!value) throw std::runtime_error("国服登录窗口的 WebView2 不可用");
    controller = retain(value);
    ICoreWebView2* raw = nullptr;
    ok(controller->get_CoreWebView2(&raw), "无法获取国服登录窗口的 WebView2");
    web.reset(raw);
    resize();
    controller->put_IsVisible(visible);
}

void LoginView::resize() {
    RECT bounds{};
    if (controller && GetClientRect(window, &bounds)) controller->put_Bounds(bounds);
}

void LoginView::close() {
    if (controller) controller->Close();
    web.reset();
    controller.reset();
    if (window) DestroyWindow(window);
}

struct PendingPopup {
    Com<ICoreWebView2NewWindowRequestedEventArgs> args;
    Com<ICoreWebView2Deferral> deferral;

    ~PendingPopup() { complete(nullptr); }
    HRESULT complete(ICoreWebView2* web) {
        if (!deferral) return S_OK;
        const auto assigned = web ? args->put_NewWindow(web) : S_OK;
        if (!web || FAILED(assigned)) args->put_Handled(TRUE);
        const auto completed = deferral->Complete();
        deferral.reset();
        return FAILED(assigned) ? assigned : completed;
    }
};

std::string trade_cookie(ICoreWebView2CookieList& cookies) {
    UINT count = 0;
    ok(cookies.get_Count(&count), "无法读取国服交易站 Cookie");
    for (UINT index = 0; index < count; ++index) {
        ICoreWebView2Cookie* raw = nullptr;
        ok(cookies.GetValueAtIndex(index, &raw), "无法读取国服交易站 Cookie");
        const Com<ICoreWebView2Cookie> cookie(raw);
        wchar_t* name = nullptr;
        ok(cookie->get_Name(&name), "无法读取国服交易站 Cookie");
        const CoString owned_name(name, &CoTaskMemFree);
        if (!name || std::wstring_view(name) != L"POESESSID") continue;
        wchar_t* value = nullptr;
        ok(cookie->get_Value(&value), "无法读取国服交易站 Cookie");
        const CoString owned_value(value, &CoTaskMemFree);
        if (value) return utf8(value);
    }
    return {};
}

Com<ICoreWebView2CookieManager> cookie_manager(ICoreWebView2& web) {
    const auto api = query<ICoreWebView2_2>(web, IID_ICoreWebView2_2);
    if (!api) throw std::runtime_error("当前 WebView2 无法读取国服登录会话");
    ICoreWebView2CookieManager* raw = nullptr;
    ok(api->get_CookieManager(&raw), "无法获取国服登录会话");
    return Com<ICoreWebView2CookieManager>(raw);
}

void restore_session_cookie(ICoreWebView2& web, std::string_view value) {
    const auto manager = cookie_manager(web);
    ICoreWebView2Cookie* raw = nullptr;
    ok(manager->CreateCookie(L"POESESSID", wide(value).c_str(), L"poe.game.qq.com", L"/", &raw), "无法恢复国服会话");
    const Com<ICoreWebView2Cookie> cookie(raw);
    ok(cookie->put_IsSecure(TRUE), "无法恢复国服会话");
    ok(cookie->put_IsHttpOnly(TRUE), "无法恢复国服会话");
    ok(manager->AddOrUpdateCookie(cookie.get()), "无法恢复国服会话");
}

Com<ICoreWebView2Profile2> browsing_profile(ICoreWebView2& web) {
    const auto api = query<ICoreWebView2_13>(web, IID_ICoreWebView2_13);
    if (!api) throw std::runtime_error("请更新 WebView2 后再清除官网登录数据。");
    ICoreWebView2Profile* raw = nullptr;
    ok(api->get_Profile(&raw), "无法打开国服登录的浏览器档案");
    const Com<ICoreWebView2Profile> profile(raw);
    if (!profile) throw std::runtime_error("无法打开国服登录的浏览器档案");
    auto extended = query<ICoreWebView2Profile2>(*profile, IID_ICoreWebView2Profile2);
    if (!extended) throw std::runtime_error("请更新 WebView2 后再清除官网登录数据。");
    return extended;
}

void restrict_settings(ICoreWebView2& web) {
    ICoreWebView2Settings* raw = nullptr;
    ok(web.get_Settings(&raw), "无法设置国服登录窗口权限");
    const Com<ICoreWebView2Settings> settings(raw);
    ok(settings->put_IsWebMessageEnabled(FALSE), "无法关闭国服登录窗口的应用消息");
    ok(settings->put_AreHostObjectsAllowed(FALSE), "无法关闭国服登录窗口的宿主对象");
    settings->put_AreDevToolsEnabled(FALSE);
    settings->put_AreDefaultContextMenusEnabled(FALSE);
    if (const auto autofill = query<ICoreWebView2Settings4>(*settings, IID_ICoreWebView2Settings4)) {
        autofill->put_IsPasswordAutosaveEnabled(FALSE);
        autofill->put_IsGeneralAutofillEnabled(FALSE);
    }
}

void restrict_web_actions(ICoreWebView2& web) {
    EventRegistrationToken token{};
    const auto permission = handler<ICoreWebView2PermissionRequestedEventHandler, ICoreWebView2*, ICoreWebView2PermissionRequestedEventArgs*>(
        IID_ICoreWebView2PermissionRequestedEventHandler, [](auto*, auto* args) { return args->put_State(COREWEBVIEW2_PERMISSION_STATE_DENY); });
    ok(web.add_PermissionRequested(permission.get(), &token), "无法限制国服登录窗口的权限请求");
    const auto downloads = query<ICoreWebView2_4>(web, IID_ICoreWebView2_4);
    const auto download = handler<ICoreWebView2DownloadStartingEventHandler, ICoreWebView2*, ICoreWebView2DownloadStartingEventArgs*>(
        IID_ICoreWebView2DownloadStartingEventHandler, [](auto*, auto* args) { return args->put_Cancel(TRUE); });
    if (downloads) ok(downloads->add_DownloadStarting(download.get(), &token), "无法禁用国服登录窗口的下载");
}

}

struct TradeLoginWindow::State : std::enable_shared_from_this<State> {
    Mode mode = Mode::sign_in;
    Cookie cookie;
    Closed closed;
    std::string saved_session;
    std::optional<LoginClock::time_point> deadline;
    std::optional<LoginClock::time_point> next_cookie_check;
    Com<ICoreWebView2Environment10> environment;
    std::shared_ptr<LoginView> main;
    std::shared_ptr<LoginView> popup;
    bool reading_cookie = false;

    bool interactive() const { return mode == Mode::sign_in || mode == Mode::switch_account; }
    void start(HWND owner, const std::filesystem::path& directory, const std::filesystem::path& profile);
    void create_controller(const std::shared_ptr<LoginView>& view, std::shared_ptr<PendingPopup> request = {});
    void start_root(LoginView& view);
    void clear_profile(ICoreWebView2& web);
    void listen(LoginView& view, bool is_popup);
    void open_popup(ICoreWebView2NewWindowRequestedEventArgs& args);
    void navigation_complete(ICoreWebView2& web, ICoreWebView2NavigationCompletedEventArgs& args);
    void read_cookie(ICoreWebView2& web, bool before_restore = false);
    void navigate_for_restore(std::string_view current);
    void poll();
    void finish(std::string_view reason);
};

void TradeLoginWindow::State::start(HWND owner, const std::filesystem::path& directory, const std::filesystem::path& profile) {
    const auto weak = weak_from_this();
    main = std::make_shared<LoginView>();
    main->on_close = [weak] { if (const auto self = weak.lock()) self->finish({}); };
    main->open(owner, false, interactive());
    if (!interactive()) deadline = LoginClock::now() + background_timeout;
    const auto ready = handler<ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler, HRESULT, ICoreWebView2Environment*>(
        IID_ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler, [weak](HRESULT status, auto* value) {
            const auto self = weak.lock();
            if (!self || !self->main) return S_OK;
            try {
                ok(status, "无法启动国服登录窗口的 WebView2");
                if (value) self->environment = query<ICoreWebView2Environment10>(*value, IID_ICoreWebView2Environment10);
                if (!self->environment) throw std::runtime_error("请更新 WebView2 后重试或手动填写会话");
                self->create_controller(self->main);
            } catch (const std::exception& error) { self->finish(error.what()); }
            return S_OK;
        });
    ok(factory(directory)(nullptr, profile.c_str(), nullptr, ready.get()), "无法打开国服登录窗口的 WebView2");
}

void TradeLoginWindow::State::create_controller(const std::shared_ptr<LoginView>& view, std::shared_ptr<PendingPopup> request) {
    ICoreWebView2ControllerOptions* raw = nullptr;
    ok(environment->CreateCoreWebView2ControllerOptions(&raw), "无法隔离国服登录窗口");
    const Com<ICoreWebView2ControllerOptions> options(raw);
    const auto ready = handler<ICoreWebView2CreateCoreWebView2ControllerCompletedHandler, HRESULT, ICoreWebView2Controller*>(
        IID_ICoreWebView2CreateCoreWebView2ControllerCompletedHandler,
        [weak = weak_from_this(), weak_view = std::weak_ptr(view), request = std::move(request)](HRESULT status, auto* controller) {
            const auto self = weak.lock();
            const auto target = weak_view.lock();
            if (!self || !target || !target->window) {
                if (controller) controller->Close();
                return S_OK;
            }
            try {
                ok(status, "无法创建国服登录窗口的 WebView2");
                target->attach(controller, self->interactive());
                if (request) {
                    self->listen(*target, true);
                    ok(request->complete(target->web.get()), "无法打开国服授权页面");
                } else self->start_root(*target);
            } catch (const std::exception& error) {
                if (request) request->complete(nullptr);
                self->finish(error.what());
            }
            return S_OK;
        });
    ok(environment->CreateCoreWebView2ControllerWithOptions(view->window, options.get(), ready.get()), "无法创建国服登录窗口");
}

void TradeLoginWindow::State::start_root(LoginView& view) {
    listen(view, false);
    if (mode == Mode::clear || mode == Mode::switch_account) clear_profile(*view.web);
    else if (mode == Mode::restore) read_cookie(*view.web, true);
    else ok(view.web->Navigate(trade_url), "无法打开国服交易站");
}

void TradeLoginWindow::State::clear_profile(ICoreWebView2& web) {
    const auto profile = browsing_profile(web);
    const auto completed = handler<ICoreWebView2ClearBrowsingDataCompletedHandler, HRESULT>(
        IID_ICoreWebView2ClearBrowsingDataCompletedHandler, [weak = weak_from_this()](HRESULT status) {
            const auto self = weak.lock();
            if (!self || !self->closed) return S_OK;
            if (FAILED(status)) self->finish("无法清除官网登录数据，请重试。");
            else if (self->mode == Mode::clear) self->finish({});
            else if (FAILED(self->main->web->Navigate(trade_url))) self->finish("无法打开国服交易站。");
            return S_OK;
        });
    ok(profile->ClearBrowsingDataAll(completed.get()), "无法清除官网登录数据，请重试。");
}

void TradeLoginWindow::State::listen(LoginView& view, bool is_popup) {
    auto& web = *view.web;
    restrict_settings(web);
    restrict_web_actions(web);
    const auto weak = weak_from_this();
    EventRegistrationToken token{};
    const auto navigate = handler<ICoreWebView2NavigationStartingEventHandler, ICoreWebView2*, ICoreWebView2NavigationStartingEventArgs*>(
        IID_ICoreWebView2NavigationStartingEventHandler, [weak, is_popup](auto*, auto* args) {
            wchar_t* uri = nullptr;
            args->get_Uri(&uri);
            const CoString owned(uri, &CoTaskMemFree);
            if (login_uri(uri, is_popup)) return S_OK;
            const auto canceled = args->put_Cancel(TRUE);
            BOOL redirected = FALSE;
            if (SUCCEEDED(args->get_IsRedirected(&redirected)) && redirected) {
                if (const auto self = weak.lock()) self->finish("官网登录跳转到了无法识别的地址，请手动填写会话。");
            }
            return canceled;
        });
    ok(web.add_NavigationStarting(navigate.get(), &token), "无法限制国服登录窗口的导航");
    const auto complete = handler<ICoreWebView2NavigationCompletedEventHandler, ICoreWebView2*, ICoreWebView2NavigationCompletedEventArgs*>(
        IID_ICoreWebView2NavigationCompletedEventHandler, [weak](auto* sender, auto* args) {
            if (const auto self = weak.lock()) self->navigation_complete(*sender, *args);
            return S_OK;
        });
    ok(web.add_NavigationCompleted(complete.get(), &token), "无法监听国服登录状态");
    const auto requested = handler<ICoreWebView2NewWindowRequestedEventHandler, ICoreWebView2*, ICoreWebView2NewWindowRequestedEventArgs*>(
        IID_ICoreWebView2NewWindowRequestedEventHandler, [weak](auto*, auto* args) {
            if (const auto self = weak.lock()) self->open_popup(*args);
            else args->put_Handled(TRUE);
            return S_OK;
        });
    ok(web.add_NewWindowRequested(requested.get(), &token), "无法限制国服登录授权弹窗");
    const auto close_requested = handler<ICoreWebView2WindowCloseRequestedEventHandler, ICoreWebView2*, IUnknown*>(
        IID_ICoreWebView2WindowCloseRequestedEventHandler, [target = view.weak_from_this()](auto*, auto*) {
            if (const auto window = target.lock(); window && window->window) PostMessageW(window->window, WM_CLOSE, 0, 0);
            return S_OK;
        });
    ok(web.add_WindowCloseRequested(close_requested.get(), &token), "无法监听国服登录窗口关闭");
    const auto failed = handler<ICoreWebView2ProcessFailedEventHandler, ICoreWebView2*, ICoreWebView2ProcessFailedEventArgs*>(
        IID_ICoreWebView2ProcessFailedEventHandler, [weak](auto*, auto*) {
            if (const auto self = weak.lock()) self->finish("国服登录窗口意外退出，请重试或手动填写会话。");
            return S_OK;
        });
    ok(web.add_ProcessFailed(failed.get(), &token), "无法监听国服登录窗口错误");
}

void TradeLoginWindow::State::open_popup(ICoreWebView2NewWindowRequestedEventArgs& args) {
    wchar_t* uri = nullptr;
    args.get_Uri(&uri);
    const CoString owned(uri, &CoTaskMemFree);
    if (!interactive() || !main || popup || !login_uri(uri, true)) { args.put_Handled(TRUE); return; }
    try {
        auto request = std::make_shared<PendingPopup>();
        request->args = retain(&args);
        ICoreWebView2Deferral* raw = nullptr;
        ok(args.GetDeferral(&raw), "无法打开国服登录授权弹窗");
        request->deferral.reset(raw);
        const auto weak = weak_from_this();
        popup = std::make_shared<LoginView>();
        popup->on_close = [weak] { if (const auto self = weak.lock()) self->popup.reset(); };
        popup->open(main->window, true, true);
        create_controller(popup, std::move(request));
    } catch (const std::exception& error) {
        args.put_Handled(TRUE);
        finish(error.what());
    }
}

void TradeLoginWindow::State::navigation_complete(ICoreWebView2& web, ICoreWebView2NavigationCompletedEventArgs& args) {
    if (!main || !closed || !cookie || mode == Mode::clear) return;
    BOOL success = FALSE;
    args.get_IsSuccess(&success);
    if (!success) {
        COREWEBVIEW2_WEB_ERROR_STATUS error{};
        args.get_WebErrorStatus(&error);
        if (error != COREWEBVIEW2_WEB_ERROR_STATUS_OPERATION_CANCELED) finish("无法加载国服登录页面，请检查网络后重试。");
        return;
    }
    wchar_t* uri = nullptr;
    web.get_Source(&uri);
    const CoString owned(uri, &CoTaskMemFree);
    if (!login_uri(uri, false, true)) {
        if (mode == Mode::restore && uri && std::wstring_view(uri) != L"about:blank") finish({});
        return;
    }
    // The trade page can finish loading before its login requests update the shared profile.
    next_cookie_check = LoginClock::now();
}

void TradeLoginWindow::State::read_cookie(ICoreWebView2& web, bool before_restore) {
    const auto manager = cookie_manager(web);
    const auto complete = handler<ICoreWebView2GetCookiesCompletedHandler, HRESULT, ICoreWebView2CookieList*>(
        IID_ICoreWebView2GetCookiesCompletedHandler, [weak = weak_from_this(), before_restore](HRESULT status, auto* list) {
            if (const auto self = weak.lock(); self && self->closed) {
                self->reading_cookie = false;
                try {
                    ok(status, "无法读取国服登录会话");
                    const auto value = list ? trade_cookie(*list) : std::string{};
                    if (before_restore) self->navigate_for_restore(value);
                    else if (!value.empty() && value != self->saved_session) {
                        const auto submit = std::exchange(self->cookie, {});
                        self->next_cookie_check.reset();
                        self->deadline.reset();
                        submit(value);
                    }
                } catch (const std::exception& error) { self->finish(error.what()); }
            }
            return S_OK;
        });
    reading_cookie = true;
    ok(manager->GetCookies(cookie_uri, complete.get()), "无法读取国服登录会话");
}

void TradeLoginWindow::State::navigate_for_restore(std::string_view current) {
    // A browser restart may discard session cookies while preserving other site data.
    if (current.empty() && !saved_session.empty()) restore_session_cookie(*main->web, saved_session);
    ok(main->web->Navigate(trade_url), "无法打开国服交易站");
}

void TradeLoginWindow::State::poll() {
    if (!closed) return;
    const auto now = LoginClock::now();
    if (deadline && now >= *deadline) {
        finish(mode == Mode::clear ? "清除官网登录数据超时，请重试。" : "恢复官网登录超时，请重试或重新登录。");
        return;
    }
    if (reading_cookie || !next_cookie_check || now < *next_cookie_check) return;
    next_cookie_check = now + cookie_check_interval;
    try { read_cookie(*main->web); }
    catch (const std::exception& error) { finish(error.what()); }
}

void TradeLoginWindow::State::finish(std::string_view reason) {
    if (!main) return;
    // Release controllers outside WebView2 event handlers.
    const auto notify = std::exchange(closed, {});
    if (notify) notify(reason);
}

void TradeLoginWindow::open(HWND owner, const std::filesystem::path& directory, std::filesystem::path profile,
                            Mode mode, std::string_view saved_session, Cookie cookie, Closed closed) {
    close();
    profile += L"-trade-login";
    if ((mode == Mode::clear || mode == Mode::switch_account) && !std::filesystem::exists(profile)) {
        if (mode == Mode::clear) { closed({}); return; }
        mode = Mode::sign_in;
    }
    state_ = std::make_shared<State>();
    state_->mode = mode;
    state_->saved_session = saved_session;
    state_->cookie = std::move(cookie);
    state_->closed = std::move(closed);
    try { state_->start(owner, directory, profile); }
    catch (...) { close(); throw; }
}

void TradeLoginWindow::poll() {
    if (state_) state_->poll();
}

void TradeLoginWindow::close() { state_.reset(); }

}
