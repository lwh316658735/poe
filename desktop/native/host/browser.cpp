#include "browser.hpp"
#include "appearance.hpp"
#include "transfer_budget.hpp"
#include "../win_text.hpp"

#include "webview_support.hpp"
#include <cstring>
#include <cwchar>

namespace poe {
using namespace webview;
namespace {

constexpr std::wstring_view local_page = L"https://poe.local/index.html";
constexpr wchar_t local_host[] = L"poe.local";
constexpr std::size_t message_limit = 2 * 1024 * 1024;
constexpr COREWEBVIEW2_COLOR browser_background{
    255, GetRValue(content_background), GetGValue(content_background), GetBValue(content_background)};

Com<ICoreWebView2ControllerOptions> startup_options(ICoreWebView2Environment10* environment) {
    if (!environment) return {};
    ICoreWebView2ControllerOptions* raw = nullptr;
    if (FAILED(environment->CreateCoreWebView2ControllerOptions(&raw))) return {};
    Com<ICoreWebView2ControllerOptions> options(raw);
    const auto background = query<ICoreWebView2ControllerOptions3>(*options, IID_ICoreWebView2ControllerOptions3);
    // Older runtimes accept the color on the controller once it exists.
    if (!background || FAILED(background->put_DefaultBackgroundColor(browser_background))) return {};
    return options;
}

bool trusted(const wchar_t* url) {
    if (!url) return false;
    const std::wstring_view value(url);
    return value == local_page || (value.starts_with(local_page) && value[local_page.size()] == L'#');
}

}

struct Browser::State : std::enable_shared_from_this<Browser::State> {
    HWND window = nullptr;
    std::filesystem::path dir;
    Page page = Page::main;
    bool desired_visible = true;
    bool loaded = false;
    TransferBudget budget;
    Com<ICoreWebView2Environment> environment;
    Com<ICoreWebView2Controller> controller;
    Com<ICoreWebView2> web;
    std::function<void(Json)> request;
    std::function<void(std::string)> failure;

    ~State() { if (controller) controller->Close(); }
    HRESULT create_controller(HRESULT status, ICoreWebView2Environment* environment);
    HRESULT attach(HRESULT status, ICoreWebView2Controller* value, bool early_background);
    void listeners();
    void incoming(ICoreWebView2WebMessageReceivedEventArgs* args);
    void bounds() const;
    WritableBuffer share(std::size_t size, const Json& metadata, std::span<const std::uint8_t> data);
};

HRESULT Browser::State::create_controller(HRESULT status, ICoreWebView2Environment* environment) {
    if (FAILED(status) || !environment) {
        failure("无法启动 WebView2，请安装或修复 Microsoft Edge WebView2 Evergreen 运行时");
        return E_FAIL;
    }
    if (page == Page::main) this->environment = retain(environment);
    const auto versioned = query<ICoreWebView2Environment10>(*environment, IID_ICoreWebView2Environment10);
    const auto options = startup_options(versioned.get());
    const auto weak = weak_from_this();
    auto callback = handler<ICoreWebView2CreateCoreWebView2ControllerCompletedHandler, HRESULT, ICoreWebView2Controller*>(
        L"{6c4819f3-c9b7-4260-8127-c9f5bde7f68c}",
        [weak, early_background = static_cast<bool>(options)](HRESULT code, auto* value) {
            if (auto state = weak.lock()) return state->attach(code, value, early_background);
            return S_OK;
        });
    const auto result = options
        ? versioned->CreateCoreWebView2ControllerWithOptions(window, options.get(), callback.get())
        : environment->CreateCoreWebView2Controller(window, callback.get());
    if (FAILED(result)) failure("无法创建 WebView2 窗口");
    return result;
}

HRESULT Browser::State::attach(HRESULT status, ICoreWebView2Controller* value, bool early_background) {
    try {
        ok(status, "无法创建 WebView2 控制器");
        if (!value) throw std::runtime_error("WebView2 控制器不可用");
        controller = retain(value);
        if (!early_background) {
            if (const auto background = query<ICoreWebView2Controller2>(*controller, IID_ICoreWebView2Controller2)) {
                ok(background->put_DefaultBackgroundColor(browser_background), "无法设置 WebView2 背景");
            }
        }
        ICoreWebView2* core = nullptr;
        ok(controller->get_CoreWebView2(&core), "无法获取 WebView2 接口");
        web.reset(core);
        const auto iid = guid(L"{A0D6DF20-3B92-416D-AA0C-437A9C727857}");
        ICoreWebView2_3* mapped = nullptr;
        ok(web->QueryInterface(iid, reinterpret_cast<void**>(&mapped)), "WebView2 运行时版本过低");
        const Com<ICoreWebView2_3> v3(mapped);
        ok(v3->SetVirtualHostNameToFolderMapping(local_host, (dir / "web").c_str(),
            COREWEBVIEW2_HOST_RESOURCE_ACCESS_KIND_DENY), "无法加载应用界面资源");
        listeners();
        bounds();
        controller->put_IsVisible(desired_visible);
        auto url = std::wstring(local_page);
        if (page == Page::task_panel) url += L"#panel";
        else if (page == Page::trade_prices) url += L"#trade-prices";
        else if (page == Page::trade_preview) url += L"#trade-preview";
        ok(web->Navigate(url.c_str()), "无法打开本地界面");
        return S_OK;
    } catch (const std::exception& error) {
        failure(error.what());
        return E_FAIL;
    }
}

void Browser::State::listeners() {
    ICoreWebView2Settings* raw_settings = nullptr;
    ok(web->get_Settings(&raw_settings), "无法设置 WebView2 安全选项");
    const Com<ICoreWebView2Settings> settings(raw_settings);
    settings->put_AreHostObjectsAllowed(FALSE);
    settings->put_AreDevToolsEnabled(FALSE);
    settings->put_AreDefaultContextMenusEnabled(FALSE);
    settings->put_AreDefaultScriptDialogsEnabled(FALSE);
    settings->put_IsStatusBarEnabled(FALSE);
    ICoreWebView2Settings3* raw_browser_keys = nullptr;
    ok(settings->QueryInterface(IID_ICoreWebView2Settings3, reinterpret_cast<void**>(&raw_browser_keys)),
        "WebView2 运行时版本过低，无法管理浏览器快捷键");
    const Com<ICoreWebView2Settings3> browser_keys(raw_browser_keys);
    ok(browser_keys->put_AreBrowserAcceleratorKeysEnabled(FALSE), "无法禁用 WebView2 浏览器快捷键");

    if (page == Page::task_panel) {
        ICoreWebView2Settings9* regions = nullptr;
        if (SUCCEEDED(settings->QueryInterface(IID_ICoreWebView2Settings9, reinterpret_cast<void**>(&regions)))) {
            const Com<ICoreWebView2Settings9> draggable(regions);
            draggable->put_IsNonClientRegionSupportEnabled(TRUE);
        }
    }
    EventRegistrationToken token{};
    const auto weak = weak_from_this();
    auto navigation = handler<ICoreWebView2NavigationStartingEventHandler, ICoreWebView2*, ICoreWebView2NavigationStartingEventArgs*>(
        L"{9adbe429-f36d-432b-9ddc-f8881fbd76e3}", [](auto*, auto* args) {
            wchar_t* uri = nullptr;
            args->get_Uri(&uri);
            CoString owned(uri, &CoTaskMemFree);
            return args->put_Cancel(!trusted(owned.get()));
        });
    ok(web->add_NavigationStarting(navigation.get(), &token), "无法限制 WebView2 导航");
    auto popup = handler<ICoreWebView2NewWindowRequestedEventHandler, ICoreWebView2*, ICoreWebView2NewWindowRequestedEventArgs*>(
        L"{d4c185fe-c81c-4989-97af-2d3fa7ab5651}", [](auto*, auto* args) { return args->put_Handled(TRUE); });
    ok(web->add_NewWindowRequested(popup.get(), &token), "无法限制 WebView2 弹窗");
    auto permission = handler<ICoreWebView2PermissionRequestedEventHandler, ICoreWebView2*, ICoreWebView2PermissionRequestedEventArgs*>(
        L"{15e1c6a3-c72a-4df3-91d7-d097fbec6bfd}", [](auto*, auto* args) {
            return args->put_State(COREWEBVIEW2_PERMISSION_STATE_DENY);
        });
    ok(web->add_PermissionRequested(permission.get(), &token), "无法限制 WebView2 权限");
    auto message = handler<ICoreWebView2WebMessageReceivedEventHandler, ICoreWebView2*, ICoreWebView2WebMessageReceivedEventArgs*>(
        L"{57213f19-00e6-49fa-8e07-898ea01ecbd2}", [weak](auto*, auto* args) {
            if (auto state = weak.lock()) state->incoming(args);
            return S_OK;
        });
    ok(web->add_WebMessageReceived(message.get(), &token), "无法接收界面消息");
    auto completion = handler<ICoreWebView2NavigationCompletedEventHandler, ICoreWebView2*, ICoreWebView2NavigationCompletedEventArgs*>(
        L"{d33a35bf-1c49-4f98-93ab-006e0533fe1c}", [weak](auto*, auto* args) {
            if (auto state = weak.lock()) {
                BOOL success = FALSE;
                args->get_IsSuccess(&success);
                state->loaded = success != FALSE;
                if (!success) state->failure("本地界面加载失败");
            }
            return S_OK;
        });
    ok(web->add_NavigationCompleted(completion.get(), &token), "无法监听 WebView2 加载状态");
    auto failed = handler<ICoreWebView2ProcessFailedEventHandler, ICoreWebView2*, ICoreWebView2ProcessFailedEventArgs*>(
        L"{79e0aea4-990b-42d9-aa1d-0fcc2e5bc7f1}", [weak](auto*, auto*) {
            if (auto state = weak.lock()) state->failure("WebView2 进程意外退出");
            return S_OK;
        });
    ok(web->add_ProcessFailed(failed.get(), &token), "无法监听 WebView2 进程状态");
}

void Browser::State::incoming(ICoreWebView2WebMessageReceivedEventArgs* args) {
    wchar_t* source = nullptr;
    args->get_Source(&source);
    const CoString owned_source(source, &CoTaskMemFree);
    if (!trusted(owned_source.get())) return;
    wchar_t* json = nullptr;
    args->get_WebMessageAsJson(&json);
    const CoString owned(json, &CoTaskMemFree);
    if (!json || std::wcslen(json) > message_limit) return;
    auto message = Json::parse(utf8(json), nullptr, false);
    if (!message.is_object()) return;
    if (page == Page::main && text(message, "method") == "buffer.released") {
        budget.release(text(message, "transfer"));
        return;
    }
    request(std::move(message));
}

void Browser::State::bounds() const {
    if (!controller) return;
    RECT bounds{};
    GetClientRect(window, &bounds);
    controller->put_Bounds(bounds);
}

Browser::Browser() : state_(std::make_shared<State>()) {}
Browser::~Browser() = default;

void Browser::open(HWND owner, const std::filesystem::path& directory, const std::filesystem::path& profile,
                   Page page, std::function<void(Json)> request, std::function<void(std::string)> failed) {
    state_->window = owner;
    state_->dir = directory;
    state_->page = page;
    state_->request = std::move(request);
    state_->failure = std::move(failed);
    const std::weak_ptr weak = state_;
    auto callback = handler<ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler, HRESULT, ICoreWebView2Environment*>(
        L"{4e8a3389-c9d8-4bd2-b6b5-124fee6cc14d}", [weak](HRESULT status, auto* environment) {
            if (auto state = weak.lock()) return state->create_controller(status, environment);
            return S_OK;
        });
    ok(factory(directory)(nullptr, profile.c_str(), nullptr, callback.get()),
       "WebView2 运行时不可用，请安装 Microsoft Edge WebView2 Evergreen");
}

void Browser::resize(HWND owner) { if (state_->window == owner) state_->bounds(); }
void Browser::visible(bool value) {
    state_->desired_visible = value;
    if (state_->controller) state_->controller->put_IsVisible(value);
}
bool Browser::ready() const { return state_->loaded; }
void Browser::send(const Json& message) {
    if (!state_->web) return;
    auto encoded = message.dump(-1, ' ', false, Json::error_handler_t::replace);
    state_->web->PostWebMessageAsJson(wide(encoded).c_str());
}

Browser::WritableBuffer Browser::State::share(std::size_t size, const Json& metadata, std::span<const std::uint8_t> data) {
    if (!environment || !web) throw std::runtime_error("主窗口尚未就绪");
    const auto buffers = query<ICoreWebView2Environment12>(*environment, IID_ICoreWebView2Environment12);
    const auto messaging = query<ICoreWebView2_17>(*web, IID_ICoreWebView2_17);
    if (!buffers || !messaging) throw std::runtime_error("请更新 WebView2 运行时后打开游戏资源");
    ICoreWebView2SharedBuffer* raw = nullptr;
    ok(buffers->CreateSharedBuffer(size, &raw), "无法分配资源共享缓冲区");
    const std::shared_ptr<ICoreWebView2SharedBuffer> buffer(raw, [](auto* value) {
        value->Close();
        value->Release();
    });
    BYTE* destination = nullptr;
    ok(buffer->get_Buffer(&destination), "无法访问资源共享缓冲区");
    if (!data.empty()) std::memcpy(destination, data.data(), data.size());
    const auto access = data.empty() ? COREWEBVIEW2_SHARED_BUFFER_ACCESS_READ_WRITE : COREWEBVIEW2_SHARED_BUFFER_ACCESS_READ_ONLY;
    ok(messaging->PostSharedBufferToScript(buffer.get(), access, wide(metadata.dump()).c_str()), "无法向主窗口发送资源缓冲区");
    return {{destination, size}, buffer};
}

void Browser::send_read_only_buffer(std::span<const std::uint8_t> data, const Json& metadata) {
    if (data.empty()) throw std::runtime_error("资源缓冲区为空");
    const auto id = state_->budget.reserve(data.size());
    try {
        auto info = metadata;
        info["transfer"] = id;
        state_->share(data.size(), info, data);
    } catch (...) {
        state_->budget.release(id);
        throw;
    }
}

Browser::WritableBuffer Browser::send_writable_buffer(std::size_t size, const Json& metadata) {
    const auto id = state_->budget.reserve(size);
    try {
        auto result = state_->share(size, metadata, {});
        // UI 线程销毁上传映射后再归还额度，脚本提前释放不能缩短校验期。
        auto owner = std::move(result.lifetime);
        auto* mapping = owner.get();
        result.lifetime = std::shared_ptr<void>(mapping, [state = state_, id, owner = std::move(owner)](void*) mutable {
            owner.reset();
            state->budget.release(id);
        });
        return result;
    } catch (...) {
        state_->budget.release(id);
        throw;
    }
}

}
