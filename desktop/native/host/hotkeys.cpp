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
    std::function<void(std::string_view)> log;
    std::mutex mutex;
    std::vector<Binding> bindings;
    std::set<unsigned> down;
    std::map<unsigned, std::string> momentary;
    DWORD thread_id = 0;
    std::jthread listener;

    State(Notify send, std::function<void(std::string_view)> report) : notify(std::move(send)), log(std::move(report)) {}
    void run(std::promise<DWORD> ready);
    void incoming(WPARAM event, const KBDLLHOOKSTRUCT& data);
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
            try { current->incoming(event, key); }
            catch (const std::exception& error) { OutputDebugStringA(error.what()); }
        }
    }
    return CallNextHookEx(nullptr, code, event, data);
}

void Hotkeys::State::incoming(WPARAM event, const KBDLLHOOKSTRUCT& data) {
    const std::lock_guard lock(mutex);
    const auto key = data.vkCode;
    if (event == WM_KEYUP || event == WM_SYSKEYUP) {
        down.erase(key);
        if (const auto active = momentary.find(key); active != momentary.end()) {
            notify(active->second, "up");
            momentary.erase(active);
        }
        return;
    }
    if (!down.insert(key).second) return;
    if (key == VK_ESCAPE) {
        notify("stop", "toggle");
        return;
    }
    unsigned modifiers = 0;
    for (const auto other : down) if (other != key) modifiers |= modifier(other);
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
    if (!matched) return;
    if (matched->momentary) momentary[key] = matched->action;
    notify(matched->action, matched->momentary ? "down" : "toggle");
}

Hotkeys::Hotkeys(Notify notify, std::function<void(std::string_view)> log)
    : state_(std::make_unique<State>(std::move(notify), std::move(log))) {
    std::promise<DWORD> ready;
    auto result = ready.get_future();
    state_->listener = std::jthread([state = state_.get(), promise = std::move(ready)]() mutable { state->run(std::move(promise)); });
    state_->thread_id = result.get();
}

Hotkeys::~Hotkeys() {
    if (state_->thread_id) PostThreadMessageW(state_->thread_id, WM_QUIT, 0, 0);
}

void Hotkeys::configure(const Json& settings) {
    const std::array definitions{
        std::pair{"left", text(settings, "left_hotkey", "f1")}, std::pair{"right", text(settings, "right_hotkey", "f2")},
        std::pair{"timing", text(settings, "task_control_hotkey")}, std::pair{"reforge", text(settings, "reforge_hotkey")},
        std::pair{"collect", text(settings, "collect_hotkey", text(settings, "coord_hotkey"))},
        std::pair{"previous", std::string("ctrl+up")},
        std::pair{"next", std::string("ctrl+down")},
    };
    std::vector<Binding> bindings;
    std::set<std::pair<unsigned, unsigned>> used;
    for (const auto& [action, key] : definitions) {
        if (key.empty()) continue;
        try {
            auto binding = parse(action, key);
            if (binding.key == VK_ESCAPE) throw std::runtime_error("Esc 已保留为紧急停止键");
            if (!used.emplace(binding.key, binding.modifiers).second) throw std::runtime_error("快捷键重复：" + key);
            bindings.push_back(std::move(binding));
        } catch (const std::exception& error) { state_->log(error.what()); }
    }
    std::lock_guard lock(state_->mutex);
    state_->bindings = std::move(bindings);
}

}
