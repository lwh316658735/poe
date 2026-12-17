#include "hotkeys.hpp"
#include "shortcut_queue.hpp"
#include "../map_analysis.hpp"
#include "../ocr_settings.hpp"
#include "../platform.hpp"
#include "../trade_settings.hpp"

#include <algorithm>
#include <array>
#include <atomic>
#include <future>
#include <map>
#include <mutex>
#include <set>
#include <thread>
#include <utility>

namespace poe {
namespace {

constexpr unsigned control = 1, shift = 2, alt = 4, windows = 8;
constexpr UINT watch_trade_message = WM_APP + 1;
constexpr auto reserved_home_message = "Home 已保留为显示或隐藏主窗口";

bool window_toggle_key(unsigned key, unsigned modifiers) {
    return key == VK_HOME && modifiers == 0;
}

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
struct ItemShortcut { unsigned key; const char* action; HWND game = nullptr; };
struct Definition { const char* action; const char* setting; const char* fallback; const char* label; };
constexpr std::array definitions{
    Definition{"left", "left_hotkey", "f1", "左键连点"},
    Definition{"right", "right_hotkey", "f2", "右键连点"},
    Definition{"timing", "task_control_hotkey", "", "全部定时任务"},
    Definition{"reforge", "reforge_hotkey", "", "洗练任务启停"},
    Definition{"previous", nullptr, "ctrl+up", "上一个任务"},
    Definition{"next", nullptr, "ctrl+down", "下一个任务"},
    Definition{Hotkeys::trade_action, trade_hotkey_setting, default_trade_hotkey, "查价"},
    Definition{ocr::toggle_action, ocr::hotkey_setting, ocr::default_hotkey, "自动药剂启停"},
    Definition{Hotkeys::map_analysis_action, map_analysis_hotkey_setting, default_map_analysis_hotkey, "地图词缀分析"},
};

std::string configured_key(const Definition& definition, const Json& settings) {
    return definition.setting ? text(settings, definition.setting, definition.fallback) : definition.fallback;
}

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

Binding checked_binding(const Definition& definition, const std::string& shortcut) {
    auto binding = parse(definition.action, shortcut);
    if (binding.key == VK_ESCAPE) throw std::runtime_error("Esc 已保留为紧急停止键");
    if (window_toggle_key(binding.key, binding.modifiers)) throw std::runtime_error(reserved_home_message);
    if (binding.action == Hotkeys::trade_action && modifier(binding.key)) throw std::runtime_error("查价快捷键需要一个普通按键");
    if (binding.action == ocr::toggle_action && modifier(binding.key)) throw std::runtime_error("自动药剂快捷键需要一个普通按键");
    if (binding.action == Hotkeys::map_analysis_action && modifier(binding.key)) throw std::runtime_error("地图词缀分析快捷键需要一个普通按键");
    return binding;
}

bool same_shortcut(const Binding& left, const Binding& right) {
    return left.key == right.key && left.modifiers == right.modifiers;
}

std::optional<Binding> existing_binding(const Definition& definition, const Json& settings) {
    const auto shortcut = configured_key(definition, settings);
    if (shortcut.empty()) return std::nullopt;
    try { return checked_binding(definition, shortcut); }
    catch (const std::runtime_error&) { return std::nullopt; }
}

}

struct Hotkeys::State {
    inline static thread_local State* current = nullptr;
    Notify notify;
    CaptureNotify capture_notify;
    std::function<void(std::string_view)> log;
    GameAtCursor game_at_cursor;
    std::mutex mutex;
    std::vector<Binding> bindings;
    std::set<unsigned> down;
    std::set<unsigned> captured_down;
    std::map<unsigned, std::string> momentary;
    std::optional<ItemShortcut> item_shortcut;
    std::string trade_warning;
    std::optional<Capture> capture;
    std::string coordinate_session;
    DWORD thread_id = 0;
    std::atomic<bool> listening{false};
    TradeMouseWatch trade_watch;
    HHOOK mouse_hook = nullptr;
    std::jthread listener;

    State(Notify send, CaptureNotify send_capture, std::function<void(std::string_view)> report, GameAtCursor game)
        : notify(std::move(send)), capture_notify(std::move(send_capture)), log(std::move(report)),
          game_at_cursor(std::move(game)) {}
    void run(std::promise<DWORD> ready);
    void watch_trade_window(TradeMouseWatch watch);
    bool incoming(WPARAM event, const KBDLLHOOKSTRUCT& data);
    bool release_key(unsigned key);
    bool begin_map_shortcut(unsigned key);
    unsigned modifiers_down(unsigned except = 0) const;
    void cancel_capture();
    bool capture_key(unsigned key, unsigned modifiers);
    static LRESULT CALLBACK hook(int code, WPARAM event, LPARAM data);
    static LRESULT CALLBACK mouse(int code, WPARAM event, LPARAM data);
};

void Hotkeys::State::run(std::promise<DWORD> ready) {
    MSG message{};
    PeekMessageW(&message, nullptr, 0, 0, PM_NOREMOVE);
    current = this;
    const auto installed = SetWindowsHookExW(WH_KEYBOARD_LL, hook, GetModuleHandleW(nullptr), 0);
    listening = installed != nullptr;
    ready.set_value(installed ? GetCurrentThreadId() : 0);
    if (!installed) { log("无法注册全局快捷键"); return; }
    while (GetMessageW(&message, nullptr, 0, 0) > 0) {
        if (!message.hwnd && message.message == watch_trade_message) {
            watch_trade_window({reinterpret_cast<HWND>(message.lParam), message.wParam});
            continue;
        }
        TranslateMessage(&message);
        DispatchMessageW(&message);
    }
    listening = false;
    watch_trade_window({});
    notify("stop", "toggle");
    UnhookWindowsHookEx(installed);
    current = nullptr;
}

void Hotkeys::State::watch_trade_window(TradeMouseWatch watch) {
    trade_watch = watch;
    if (watch.popup && !mouse_hook) {
        mouse_hook = SetWindowsHookExW(WH_MOUSE_LL, mouse, GetModuleHandleW(nullptr), 0);
        if (!mouse_hook) log("无法监听查价浮窗外的点击，请按 Esc 关闭浮窗");
    } else if (!watch.popup && mouse_hook) {
        if (!UnhookWindowsHookEx(mouse_hook)) log("无法卸载查价浮窗鼠标监听");
        mouse_hook = nullptr;
    }
}

LRESULT CALLBACK Hotkeys::State::mouse(int code, WPARAM event, LPARAM data) {
    if (code == HC_ACTION && current) {
        const auto watch = current->trade_watch;
        const auto& input = *reinterpret_cast<const MSLLHOOKSTRUCT*>(data);
        // 按下时就确定命中窗口，避免 UI 线程处理消息时菜单已收起或浮窗已重新布局。
        if (watch.outside_press(event, input, [](POINT point) {
            return TradeWindowHit::from(WindowFromPoint(point));
        })) {
            PostMessageW(watch.popup, TradeMouseWatch::outside_press_message, watch.session, 0);
        }
    }
    return CallNextHookEx(nullptr, code, event, data);
}

LRESULT CALLBACK Hotkeys::State::hook(int code, WPARAM event, LPARAM data) {
    if (code == HC_ACTION && current) {
        const auto& key = *reinterpret_cast<const KBDLLHOOKSTRUCT*>(data);
        if (!(key.flags & LLKHF_INJECTED)) {
            try { if (current->incoming(event, key)) return 1; }
            catch (const std::exception& error) {
                current->listening = false;
                OutputDebugStringA(error.what());
                // 退出消息循环后统一发出停止信号并卸载钩子。
                PostQuitMessage(1);
            }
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
    } else if (window_toggle_key(key, modifiers)) {
        capture_notify(capture->session, {}, reserved_home_message);
    } else {
        const auto shortcut = captured_shortcut(key, modifiers);
        capture_notify(capture->session, shortcut, shortcut.empty() ? "这个按键不受支持，请换一个。" : "");
    }
    return true;
}

unsigned Hotkeys::State::modifiers_down(unsigned except) const {
    unsigned modifiers = 0;
    for (const auto key : down) if (key != except) modifiers |= modifier(key);
    return modifiers;
}

bool Hotkeys::State::release_key(unsigned key) {
    down.erase(key);
    if (const auto active = momentary.find(key); active != momentary.end()) {
        notify(active->second, "up");
        momentary.erase(active);
    }
    if (item_shortcut && !down.contains(item_shortcut->key) && !modifiers_down()) {
        const auto shortcut = *std::exchange(item_shortcut, std::nullopt);
        if (!capture && (!shortcut.game || GetForegroundWindow() == shortcut.game)) notify(shortcut.action, "toggle");
    }
    return captured_down.erase(key) != 0;
}

bool Hotkeys::State::begin_map_shortcut(unsigned key) {
    const auto game = reinterpret_cast<HWND>(game_at_cursor());
    if (!game) return false;
    // Ctrl+F 会聚焦游戏内的搜索框，影响接下来的物品复制。
    captured_down.insert(key);
    item_shortcut = ItemShortcut{key, Hotkeys::map_analysis_action, game};
    return true;
}

bool Hotkeys::State::incoming(WPARAM event, const KBDLLHOOKSTRUCT& data) {
    const std::lock_guard lock(mutex);
    const auto key = data.vkCode;
    if (event == WM_KEYUP || event == WM_SYSKEYUP) return release_key(key);
    if (!down.insert(key).second) return captured_down.contains(key);
    if (key == VK_ESCAPE) {
        item_shortcut.reset();
        notify(ShortcutQueue::escape_action, "toggle");
    }
    if (!coordinate_session.empty()) {
        if (key != VK_ESCAPE) {
            const auto modifiers = modifiers_down(key);
            if (std::ranges::any_of(bindings, [&](const auto& binding) {
                return binding.action == Hotkeys::trade_action && binding.key == key && binding.modifiers == modifiers;
            })) item_shortcut = ItemShortcut{key, Hotkeys::trade_action};
            return false;
        }
        captured_down.insert(key);
        notify(ShortcutQueue::cancel_coordinate_action, coordinate_session);
        return true;
    }
    const auto modifiers = modifiers_down(key);
    if (capture && GetForegroundWindow() != capture->owner) cancel_capture();
    if (capture) return capture_key(key, modifiers);
    if (key == VK_ESCAPE) return false;
    if (window_toggle_key(key, modifiers)) {
        notify(Hotkeys::toggle_window_action, "toggle");
        return false;
    }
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
    if (matched->action == Hotkeys::map_analysis_action) return begin_map_shortcut(key);
    if (matched->action == Hotkeys::trade_action) {
        item_shortcut = ItemShortcut{key, Hotkeys::trade_action};
        return false;
    }
    if (matched->momentary) momentary[key] = matched->action;
    notify(matched->action, matched->momentary ? "down" : "toggle");
    return false;
}

Hotkeys::Hotkeys(Notify notify, CaptureNotify capture_notify, std::function<void(std::string_view)> log, GameAtCursor game_at_cursor)
    : state_(std::make_unique<State>(std::move(notify), std::move(capture_notify), std::move(log), std::move(game_at_cursor))) {
    std::promise<DWORD> ready;
    auto result = ready.get_future();
    state_->listener = std::jthread([state = state_.get(), promise = std::move(ready)]() mutable { state->run(std::move(promise)); });
    state_->thread_id = result.get();
}

Hotkeys::~Hotkeys() {
    if (state_->thread_id) PostThreadMessageW(state_->thread_id, WM_QUIT, 0, 0);
}

bool Hotkeys::available() const { return state_->listening.load(); }

void Hotkeys::watch_trade_window(TradeMouseWatch watch) {
    if (available() && !PostThreadMessageW(state_->thread_id, watch_trade_message, watch.session,
                                          reinterpret_cast<LPARAM>(watch.popup))) {
        state_->log("无法更新查价浮窗鼠标监听");
    }
}

void Hotkeys::begin_capture(HWND owner, std::string session) {
    const std::lock_guard lock(state_->mutex);
    if (!available()) throw std::runtime_error("全局快捷键监听不可用");
    if (!state_->coordinate_session.empty()) throw std::runtime_error("请先完成坐标采集");
    if (GetForegroundWindow() != owner) throw std::runtime_error("请将主窗口切到前台后采集快捷键");
    state_->item_shortcut.reset();
    state_->capture = Capture{owner, std::move(session)};
}

void Hotkeys::cancel_capture(std::string_view session) {
    const std::lock_guard lock(state_->mutex);
    if (state_->capture && (session.empty() || state_->capture->session == session)) state_->cancel_capture();
}

void Hotkeys::begin_coordinate_capture(std::string_view session) {
    const std::lock_guard lock(state_->mutex);
    if (!available()) throw std::runtime_error("无法监听 Esc，请重新启动应用后再采集坐标");
    if (state_->capture) state_->cancel_capture();
    state_->item_shortcut.reset();
    state_->coordinate_session = session;
}

void Hotkeys::end_coordinate_capture() {
    const std::lock_guard lock(state_->mutex);
    state_->coordinate_session.clear();
}

void Hotkeys::configure(const Json& settings, const Json& previous) {
    if (!previous.empty() && std::ranges::all_of(definitions, [&](const auto& definition) {
        return configured_key(definition, settings) == configured_key(definition, previous);
    })) return;
    std::vector<Binding> bindings;
    std::string trade_warning;
    for (const auto& definition : definitions) {
        const auto key = configured_key(definition, settings);
        if (key.empty()) continue;
        try {
            auto binding = checked_binding(definition, key);
            if (std::ranges::any_of(bindings, [&](const auto& prior) { return same_shortcut(prior, binding); })) {
                throw std::runtime_error("快捷键已被其他操作使用，请重新设置：" + key);
            }
            bindings.push_back(std::move(binding));
        } catch (const std::exception& error) {
            if (std::string_view(definition.action) == trade_action) trade_warning = error.what();
            state_->log(std::string(definition.label) + "：" + error.what());
        }
    }
    std::lock_guard lock(state_->mutex);
    state_->bindings = std::move(bindings);
    state_->trade_warning = std::move(trade_warning);
    state_->item_shortcut.reset();
}

void Hotkeys::validate_changes(const Json& settings, const Json& changes) {
    if (!changes.is_object()) throw std::runtime_error("应用设置改动须为 JSON 对象");
    auto next = settings;
    next.update(changes);
    for (const auto& definition : definitions) {
        if (!definition.setting || !changes.contains(definition.setting)) continue;
        const auto& value = changes.at(definition.setting);
        if (!value.is_string()) throw std::runtime_error("快捷键设置格式无效");
        const auto& shortcut = value.get_ref<const std::string&>();
        if (shortcut.empty() || shortcut == configured_key(definition, settings)) continue;
        const auto binding = checked_binding(definition, shortcut);
        for (const auto& other : definitions) {
            if (&definition == &other) continue;
            const auto existing = existing_binding(other, next);
            if (existing && same_shortcut(binding, *existing)) {
                throw std::runtime_error(std::string("该快捷键已用于「") + other.label + "」");
            }
        }
    }
}

std::string Hotkeys::trade_warning() const {
    const std::lock_guard lock(state_->mutex);
    return available() ? state_->trade_warning : "全局快捷键监听不可用";
}

}
