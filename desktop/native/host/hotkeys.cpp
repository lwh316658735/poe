#include "hotkeys.hpp"
#include "../platform.hpp"

#include <array>
#include <future>
#include <map>
#include <mutex>
#include <set>
#include <thread>

namespace poe {
namespace {

constexpr unsigned control = 1, shift = 2, alt = 4, windows = 8;

unsigned modifier(unsigned key) {
    switch (key) {
    case VK_CONTROL: case VK_LCONTROL: case VK_RCONTROL: return control;
    case VK_SHIFT: case VK_LSHIFT: case VK_RSHIFT: return shift;
    case VK_MENU: case VK_LMENU: case VK_RMENU: return alt;
    case VK_LWIN: case VK_RWIN: return windows;
    default: return 0;
    }
}

struct Binding { std::string action; unsigned key; unsigned modifiers; bool momentary; };
struct Capture { HWND owner; std::string session; };

std::string captured_shortcut(unsigned key, unsigned modifiers) {
    const auto name = virtual_key_name(key);
    if (name.empty()) return {};
    std::string shortcut;
    if (modifiers & control) shortcut += "ctrl+";
    if (modifiers & shift) shortcut += "shift+";
    if (modifiers & alt) shortcut += "alt+";
    if (modifiers & windows) shortcut += "win+";
    return shortcut + name;
}

Binding parse(std::string action, std::string value) {
    Binding binding{std::move(action), 0, 0, false};
    for (std::size_t from = 0;;) {
        const auto next = value.find('+', from);
        auto name = std::string_view(value).substr(from, next - from);
        const auto start = name.find_first_not_of(" \t");
        if (start == name.npos) throw std::runtime_error("快捷键缺少按键");
        const auto key = virtual_key(name.substr(start, name.find_last_not_of(" \t") - start + 1));
        if (next == std::string::npos) { binding.key = key; break; }
        const auto bit = modifier(key);
        if (!bit) throw std::runtime_error("组合快捷键须由修饰键和一个普通按键组成");
        binding.modifiers |= bit;
        from = next + 1;
    }
    binding.momentary = binding.modifiers == 0 && (binding.action == "left" || binding.action == "right");
    return binding;
}

}

struct Hotkeys::State {
    inline static thread_local State* current = nullptr;
    Notify notify;
    CaptureNotify capture_notify;
    std::function<void(std::string_view)> log;
    std::mutex mutex;
    std::vector<Binding> bindings;
    std::set<unsigned> down;
    std::set<unsigned> captured_down;
    std::map<unsigned, std::string> momentary;
    std::optional<Capture> capture;
    std::string coordinate_session;
    DWORD thread_id = 0;
    std::jthread listener;

    State(Notify send, CaptureNotify send_capture, std::function<void(std::string_view)> report)
        : notify(std::move(send)), capture_notify(std::move(send_capture)), log(std::move(report)) {}
    void run(std::promise<DWORD> ready);
    bool incoming(WPARAM event, const KBDLLHOOKSTRUCT& data);
    void cancel_capture();
    bool capture_key(unsigned key, unsigned modifiers);
    static LRESULT CALLBACK hook(int code, WPARAM event, LPARAM data);
};

void Hotkeys::State::run(std::promise<DWORD> ready) {
    MSG message{};
    PeekMessageW(&message, nullptr, 0, 0, PM_NOREMOVE);
    current = this;
    const auto installed = SetWindowsHookExW(WH_KEYBOARD_LL, hook, GetModuleHandleW(nullptr), 0);
    ready.set_value(installed ? GetCurrentThreadId() : 0);
    if (!installed) { log("无法注册全局快捷键"); return; }
    while (GetMessageW(&message, nullptr, 0, 0) > 0) {
        TranslateMessage(&message);
        DispatchMessageW(&message);
    }
    UnhookWindowsHookEx(installed);
    current = nullptr;
}

LRESULT CALLBACK Hotkeys::State::hook(int code, WPARAM event, LPARAM data) {
    if (code == HC_ACTION && current) {
        const auto& key = *reinterpret_cast<const KBDLLHOOKSTRUCT*>(data);
        if (!(key.flags & LLKHF_INJECTED)) {
            try { if (current->incoming(event, key)) return 1; }
            catch (const std::exception& error) { OutputDebugStringA(error.what()); }
        }
    }
    return CallNextHookEx(nullptr, code, event, data);
}

void Hotkeys::State::cancel_capture() {
    auto session = std::move(capture->session);
    capture.reset();
    capture_notify(session, {}, {});
}

bool Hotkeys::State::capture_key(unsigned key, unsigned modifiers) {
    // 录入时保留 Tab 焦点导航和系统窗口切换快捷键。
    const bool navigation = key == VK_TAB && (modifiers & (control | alt | windows)) != control;
    if (modifier(key) || navigation) return false;
    captured_down.insert(key);
    if (key == VK_ESCAPE) {
        cancel_capture();
    } else {
        const auto shortcut = captured_shortcut(key, modifiers);
        capture_notify(capture->session, shortcut, shortcut.empty() ? "这个按键不受支持，请换一个。" : "");
    }
    return true;
}

bool Hotkeys::State::incoming(WPARAM event, const KBDLLHOOKSTRUCT& data) {
    const std::lock_guard lock(mutex);
    const auto key = data.vkCode;
    if (event == WM_KEYUP || event == WM_SYSKEYUP) {
        down.erase(key);
        if (const auto active = momentary.find(key); active != momentary.end()) {
            notify(active->second, "up");
            momentary.erase(active);
        }
        return captured_down.erase(key) != 0;
    }
    if (!down.insert(key).second) return captured_down.contains(key);
    if (key == VK_ESCAPE) notify("stop", "toggle");
    if (!coordinate_session.empty()) {
        if (key != VK_ESCAPE) return false;
        captured_down.insert(key);
        notify(Hotkeys::cancel_coordinate_action, coordinate_session);
        return true;
    }
    unsigned modifiers = 0;
    for (const auto other : down) if (other != key) modifiers |= modifier(other);
    if (capture && GetForegroundWindow() != capture->owner) cancel_capture();
    if (capture) return capture_key(key, modifiers);
    if (key == VK_ESCAPE) return false;
    const bool allow_clicker_fallback = key >= VK_F1 && key <= VK_F24 &&
        (modifiers & ~(control | shift)) == 0;
    const Binding* matched = nullptr;
    for (const auto& binding : bindings) {
        if (binding.key != key) continue;
        if (binding.modifiers == modifiers) {
            matched = &binding;
            break;
        }
        if (allow_clicker_fallback && binding.momentary) matched = &binding;
    }
    if (!matched) return false;
    if (matched->momentary) momentary[key] = matched->action;
    notify(matched->action, matched->momentary ? "down" : "toggle");
    return false;
}

Hotkeys::Hotkeys(Notify notify, CaptureNotify capture_notify, std::function<void(std::string_view)> log)
    : state_(std::make_unique<State>(std::move(notify), std::move(capture_notify), std::move(log))) {
    std::promise<DWORD> ready;
    auto result = ready.get_future();
    state_->listener = std::jthread([state = state_.get(), promise = std::move(ready)]() mutable { state->run(std::move(promise)); });
    state_->thread_id = result.get();
}

Hotkeys::~Hotkeys() {
    if (state_->thread_id) PostThreadMessageW(state_->thread_id, WM_QUIT, 0, 0);
}

void Hotkeys::begin_capture(HWND owner, std::string session) {
    const std::lock_guard lock(state_->mutex);
    if (!state_->thread_id) throw std::runtime_error("全局快捷键监听不可用");
    if (!state_->coordinate_session.empty()) throw std::runtime_error("请先完成坐标采集");
    if (GetForegroundWindow() != owner) throw std::runtime_error("请将主窗口切到前台后采集快捷键");
    state_->capture = Capture{owner, std::move(session)};
}

void Hotkeys::cancel_capture(std::string_view session) {
    const std::lock_guard lock(state_->mutex);
    if (state_->capture && (session.empty() || state_->capture->session == session)) state_->cancel_capture();
}

void Hotkeys::begin_coordinate_capture(std::string_view session) {
    const std::lock_guard lock(state_->mutex);
    if (!state_->thread_id) throw std::runtime_error("无法监听 Esc，请重新启动应用后再采集坐标");
    if (state_->capture) state_->cancel_capture();
    state_->coordinate_session = session;
}

void Hotkeys::end_coordinate_capture() {
    const std::lock_guard lock(state_->mutex);
    state_->coordinate_session.clear();
}

void Hotkeys::configure(const Json& settings, const Json& previous) {
    const auto definitions = [](const Json& values) {
        using Shortcut = std::pair<std::string_view, std::string>;
        return std::array{
            Shortcut{"left", text(values, "left_hotkey", "f1")}, Shortcut{"right", text(values, "right_hotkey", "f2")},
            Shortcut{"timing", text(values, "task_control_hotkey")}, Shortcut{"reforge", text(values, "reforge_hotkey")},
            Shortcut{"previous", "ctrl+up"}, Shortcut{"next", "ctrl+down"},
        };
    };
    const auto configured = definitions(settings);
    if (!previous.empty() && configured == definitions(previous)) return;
    std::vector<Binding> bindings;
    std::set<std::pair<unsigned, unsigned>> used;
    for (const auto& [action, key] : configured) {
        if (key.empty()) continue;
        try {
            auto binding = parse(std::string(action), key);
            if (binding.key == VK_ESCAPE) throw std::runtime_error("Esc 已保留为紧急停止键");
            if (!used.emplace(binding.key, binding.modifiers).second) throw std::runtime_error("快捷键重复：" + key);
            bindings.push_back(std::move(binding));
        } catch (const std::exception& error) { state_->log(error.what()); }
    }
    std::lock_guard lock(state_->mutex);
    state_->bindings = std::move(bindings);
}

}
