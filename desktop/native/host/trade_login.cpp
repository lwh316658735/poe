#include "trade_login.hpp"
#include "webview_support.hpp"
#include "../win_text.hpp"

#include <winhttp.h>
#include <utility>

namespace poe {
using namespace webview;
namespace {

constexpr auto trade_url = L"https://poe.game.qq.com/trade";
constexpr auto cookie_uri = L"https://poe.game.qq.com/api/trade/ignore";
constexpr auto window_class = L"PoeDesktopTradeLogin";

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
    void open(HWND owner, bool popup);
    void attach(ICoreWebView2Controller* value);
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

void LoginView::open(HWND owner, bool popup) {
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
    ShowWindow(window, SW_SHOWNORMAL);
}

void LoginView::attach(ICoreWebView2Controller* value) {
    if (!value) throw std::runtime_error("国服登录窗口的 WebView2 不可用");
    controller = retain(value);
    ICoreWebView2* raw = nullptr;
    ok(controller->get_CoreWebView2(&raw), "无法获取国服登录窗口的 WebView2");
    web.reset(raw);
    resize();
    controller->put_IsVisible(TRUE);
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

void restrict_settings(ICoreWebView2& web) {
    ICoreWebView2Settings* raw = nullptr;
    ok(web.get_Settings(&raw), "无法设置国服登录窗口权限");
    const Com<ICoreWebView2Settings> settings(raw);
    ok(settings->put_IsWebMessageEnabled(FALSE), "无法关闭国服登录窗口的应用消息");
    ok(settings->put_AreHostObjectsAllowed(FALSE), "无法关闭国服登录窗口的宿主对象");
    settings->put_AreDevToolsEnabled(FALSE);
    settings->put_AreDefaultContextMenusEnabled(FALSE);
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
    Cookie cookie;
    Closed closed;
    Com<ICoreWebView2Environment10> environment;
    std::shared_ptr<LoginView> main;
    std::shared_ptr<LoginView> popup;
    bool reading_cookie = false;

    void start(HWND owner, const std::filesystem::path& directory, const std::filesystem::path& profile);
    void create_controller(const std::shared_ptr<LoginView>& view, std::shared_ptr<PendingPopup> request = {});
    void listen(LoginView& view, bool is_popup);
    void open_popup(ICoreWebView2NewWindowRequestedEventArgs& args);
    void navigation_complete(ICoreWebView2& web, ICoreWebView2NavigationCompletedEventArgs& args);
    void read_cookie(ICoreWebView2& web);
    void finish(std::string_view reason);
};

void TradeLoginWindow::State::start(HWND owner, const std::filesystem::path& directory, const std::filesystem::path& profile) {
    const auto weak = weak_from_this();
    main = std::make_shared<LoginView>();
    main->on_close = [weak] { if (const auto self = weak.lock()) self->finish({}); };
    main->open(owner, false);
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
    ok(options->put_IsInPrivateModeEnabled(TRUE), "无法启用国服登录窗口的 InPrivate 模式");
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
                target->attach(controller);
                self->listen(*target, static_cast<bool>(request));
                if (request) ok(request->complete(target->web.get()), "无法打开国服授权页面");
                else ok(target->web->Navigate(trade_url), "无法打开国服交易站");
            } catch (const std::exception& error) {
                if (request) request->complete(nullptr);
                self->finish(error.what());
            }
            return S_OK;
        });
    ok(environment->CreateCoreWebView2ControllerWithOptions(view->window, options.get(), ready.get()), "无法创建国服登录窗口");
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
    if (!main || popup || !login_uri(uri, true)) { args.put_Handled(TRUE); return; }
    try {
        auto request = std::make_shared<PendingPopup>();
        request->args = retain(&args);
        ICoreWebView2Deferral* raw = nullptr;
        ok(args.GetDeferral(&raw), "无法打开国服登录授权弹窗");
        request->deferral.reset(raw);
        const auto weak = weak_from_this();
        popup = std::make_shared<LoginView>();
        popup->on_close = [weak] { if (const auto self = weak.lock()) self->popup.reset(); };
        popup->open(main->window, true);
        create_controller(popup, std::move(request));
    } catch (const std::exception& error) {
        args.put_Handled(TRUE);
        finish(error.what());
    }
}

void TradeLoginWindow::State::navigation_complete(ICoreWebView2& web, ICoreWebView2NavigationCompletedEventArgs& args) {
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
    if (!main || !closed || reading_cookie || !login_uri(uri, false, true)) return;
    try { read_cookie(web); }
    catch (const std::exception& error) { finish(error.what()); }
}

void TradeLoginWindow::State::read_cookie(ICoreWebView2& web) {
    const auto api = query<ICoreWebView2_2>(web, IID_ICoreWebView2_2);
    if (!api) throw std::runtime_error("当前 WebView2 无法读取国服登录会话");
    ICoreWebView2CookieManager* raw = nullptr;
    ok(api->get_CookieManager(&raw), "无法获取国服登录会话");
    const Com<ICoreWebView2CookieManager> manager(raw);
    const auto complete = handler<ICoreWebView2GetCookiesCompletedHandler, HRESULT, ICoreWebView2CookieList*>(
        IID_ICoreWebView2GetCookiesCompletedHandler, [weak = weak_from_this()](HRESULT status, auto* list) {
            if (const auto self = weak.lock(); self && self->main) {
                try {
                    ok(status, "无法读取国服登录会话");
                    self->cookie(list ? trade_cookie(*list) : std::string{});
                } catch (const std::exception& error) { self->finish(error.what()); }
            }
            return S_OK;
        });
    reading_cookie = true;
    ok(manager->GetCookies(cookie_uri, complete.get()), "无法读取国服登录会话");
}

void TradeLoginWindow::State::finish(std::string_view reason) {
    if (!main) return;
    // Release controllers outside WebView2 event handlers.
    const auto notify = std::exchange(closed, {});
    if (notify) notify(reason);
}

void TradeLoginWindow::open(HWND owner, const std::filesystem::path& directory, std::filesystem::path profile,
                            Cookie cookie, Closed closed) {
    close();
    state_ = std::make_shared<State>();
    state_->cookie = std::move(cookie);
    state_->closed = std::move(closed);
    profile += L"-trade-login";
    try { state_->start(owner, directory, profile); }
    catch (...) { close(); throw; }
}

void TradeLoginWindow::close() { state_.reset(); }

}
