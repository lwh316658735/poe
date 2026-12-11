#pragma once

#include <windows.h>
#include <WebView2.h>

#include <atomic>
#include <filesystem>
#include <functional>
#include <memory>
#include <stdexcept>

namespace poe::webview {

struct Release {
    void operator()(IUnknown* value) const { if (value) value->Release(); }
};

template<class T> using Com = std::unique_ptr<T, Release>;
using CoString = std::unique_ptr<wchar_t, decltype(&CoTaskMemFree)>;

template<class T> Com<T> retain(T* value) {
    if (value) value->AddRef();
    return Com<T>(value);
}

template<class T> Com<T> query(IUnknown& value, REFIID iid) {
    T* result = nullptr;
    if (FAILED(value.QueryInterface(iid, reinterpret_cast<void**>(&result)))) return {};
    return Com<T>(result);
}

inline GUID guid(const wchar_t* name) {
    GUID value{};
    if (FAILED(IIDFromString(name, &value))) throw std::runtime_error("WebView2 接口标识无效");
    return value;
}

template<class Interface, class... Args>
class Handler final : public Interface {
public:
    Handler(GUID iid, std::function<HRESULT(Args...)> invoke) : iid_(iid), invoke_(std::move(invoke)) {}

    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID requested, void** output) override {
        if (!output) return E_POINTER;
        *output = nullptr;
        if (!IsEqualGUID(requested, IID_IUnknown) && !IsEqualGUID(requested, iid_)) return E_NOINTERFACE;
        *output = static_cast<Interface*>(this);
        AddRef();
        return S_OK;
    }
    ULONG STDMETHODCALLTYPE AddRef() override { return ++references_; }
    ULONG STDMETHODCALLTYPE Release() override {
        const auto count = --references_;
        if (!count) delete this;
        return count;
    }
    HRESULT STDMETHODCALLTYPE Invoke(Args... args) override {
        try { return invoke_(args...); }
        catch (...) { return E_FAIL; }
    }

private:
    GUID iid_;
    std::function<HRESULT(Args...)> invoke_;
    std::atomic<ULONG> references_{1};
};

template<class Interface, class... Args, class F>
Com<Interface> handler(REFIID id, F&& function) {
    return Com<Interface>(new Handler<Interface, Args...>(id, std::forward<F>(function)));
}

template<class Interface, class... Args, class F>
Com<Interface> handler(const wchar_t* id, F&& function) {
    return handler<Interface, Args...>(guid(id), std::forward<F>(function));
}

inline void ok(HRESULT result, const char* error) {
    if (FAILED(result)) throw std::runtime_error(error);
}

// Load the x64 redistributable delivered alongside the EXE at an absolute path.
inline auto factory(const std::filesystem::path& dir) {
    using Create = decltype(&CreateCoreWebView2EnvironmentWithOptions);
    static const auto module = LoadLibraryExW((dir / "WebView2Loader.dll").c_str(), nullptr,
                                              LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
    const auto function = module ? GetProcAddress(module, "CreateCoreWebView2EnvironmentWithOptions") : nullptr;
    if (!function) throw std::runtime_error("找不到发行包中的 WebView2Loader.dll");
    return reinterpret_cast<Create>(function);
}

}
