#include "platform.hpp"
#include "win_text.hpp"

#include <tlhelp32.h>
#include <array>
#include <algorithm>
#include <cctype>
#include <chrono>
#include <map>
#include <mutex>
#include <set>

namespace poe {
namespace {

using Clock = std::chrono::steady_clock;
constexpr auto discovery_interval = std::chrono::seconds(1);

struct WindowMatch { HWND window = nullptr; DWORD pid = 0; };

std::set<DWORD> game_processes() {
    const HANDLE snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snapshot == INVALID_HANDLE_VALUE) return {};
    struct Close { HANDLE handle; ~Close() { CloseHandle(handle); } } close{snapshot};
    PROCESSENTRY32W process{};
    process.dwSize = sizeof(process);
    std::set<DWORD> found;
    for (BOOL more = Process32FirstW(snapshot, &process); more; more = Process32NextW(snapshot, &process)) {
        if (_wcsicmp(process.szExeFile, L"PathOfExile_x64.exe") == 0) found.insert(process.th32ProcessID);
    }
    return found;
}

bool read_game_client(HWND window, RECT& client) {
    return GetClientRect(window, &client) && supported_resolution(client.right, client.bottom);
}

WindowMatch discover() {
    auto pids = game_processes();
    if (pids.empty()) return {};
    struct Search { const std::set<DWORD>& pids; WindowMatch match; } search{pids, {}};
    EnumWindows([](HWND window, LPARAM reference) -> BOOL {
        auto& state = *reinterpret_cast<Search*>(reference);
        DWORD pid = 0;
        GetWindowThreadProcessId(window, &pid);
        if (!state.pids.contains(pid) || !IsWindowVisible(window) || IsIconic(window) ||
            GetWindowTextLengthW(window) == 0) return TRUE;
        RECT client{};
        if (!read_game_client(window, client)) return TRUE;
        if (!state.match.pid || pid < state.match.pid) state.match = {window, pid};
        return pid != *state.pids.begin();
    }, reinterpret_cast<LPARAM>(&search));
    return search.match;
}

INPUT keyboard(WORD key, DWORD flags = 0) {
    INPUT event{};
    event.type = INPUT_KEYBOARD;
    event.ki.wVk = key;
    event.ki.dwFlags = flags;
    if (key == VK_INSERT || key == VK_DELETE || (key >= VK_PRIOR && key <= VK_DOWN) ||
        key == VK_DIVIDE || key == VK_RCONTROL || key == VK_RMENU) event.ki.dwFlags |= KEYEVENTF_EXTENDEDKEY;
    return event;
}

INPUT mouse(DWORD flags) {
    INPUT event{};
    event.type = INPUT_MOUSE;
    event.mi.dwFlags = flags;
    return event;
}

void pair_events(INPUT down, INPUT up) {
    std::array events{down, up};
    const auto sent = SendInput(static_cast<UINT>(events.size()), events.data(), sizeof(INPUT));
    if (sent == events.size()) return;
    if (sent == 1 && !SendInput(1, &up, sizeof(INPUT)) && !SendInput(1, &up, sizeof(INPUT))) {
        throw std::runtime_error("Windows 未能释放输入，请检查按键或鼠标状态");
    }
    throw std::runtime_error("Windows 未能完成输入，请检查游戏权限及窗口状态");
}

struct ClipboardGuard {
    ClipboardGuard() { if (!OpenClipboard(nullptr)) throw ClipboardBusy{}; }
    ~ClipboardGuard() { CloseClipboard(); }
};

class WindowsPlatform final : public Platform {
public:
    ~WindowsPlatform() override;
    WindowInfo game() const override;
    std::uintptr_t cached_game_at_cursor() const override;
    std::pair<int, int> cursor() const override;
    bool failsafe() const override;
    bool modifiers_pressed() const override;
    void move(int x, int y) override;
    void click(std::string_view button) override;
    void press(std::string_view key, bool game_only) override;
    bool press_if(std::string_view key, const std::function<bool()>& ready) override;
    void hold(std::string_view key) override;
    void release(std::string_view key) override;
    void clear_clipboard() override;
    std::uint32_t clipboard_sequence() const override;
    std::string read_clipboard(std::optional<std::uint32_t> after_sequence) override;

private:
    WindowInfo describe_game() const;
    void verify(bool game_only) const;
    mutable std::mutex window_mutex_;
    mutable WindowMatch target_;
    mutable Clock::time_point next_discovery_{};
    std::mutex input_mutex_;
    std::map<WORD, unsigned> held_;
};

WindowsPlatform::~WindowsPlatform() {
    for (const auto& [key, count] : held_) {
        if (!count) continue;
        auto event = keyboard(key, KEYEVENTF_KEYUP);
        if (!SendInput(1, &event, sizeof(INPUT))) OutputDebugStringW(L"POE: Windows 拒绝释放按键\n");
    }
}

WindowInfo WindowsPlatform::game() const {
    std::lock_guard lock(window_mutex_);
    const auto now = Clock::now();
    if (now >= next_discovery_) {
        target_ = discover();
        next_discovery_ = now + discovery_interval;
    }
    return describe_game();
}

std::uintptr_t WindowsPlatform::cached_game_at_cursor() const {
    // 键盘钩子只读取已发现的窗口，避免等待进程枚举。
    const std::unique_lock lock(window_mutex_, std::try_to_lock);
    if (!lock || !target_.window || target_.window != GetForegroundWindow()) return 0;
    const auto window = describe_game();
    POINT point{};
    return window.foreground && GetCursorPos(&point) &&
        window.contains(static_cast<int>(point.x), static_cast<int>(point.y)) ? window.handle : 0;
}

WindowInfo WindowsPlatform::describe_game() const {
    DWORD owner = 0;
    if (!target_.window || !GetWindowThreadProcessId(target_.window, &owner) ||
        owner != target_.pid || !IsWindowVisible(target_.window) || IsIconic(target_.window)) return {};
    RECT client{};
    POINT origin{};
    if (!read_game_client(target_.window, client) || !ClientToScreen(target_.window, &origin)) return {};
    return {
        reinterpret_cast<std::uintptr_t>(target_.window), GetForegroundWindow() == target_.window,
        static_cast<int>(origin.x), static_cast<int>(origin.y),
        static_cast<int>(client.right), static_cast<int>(client.bottom),
    };
}

std::pair<int, int> WindowsPlatform::cursor() const {
    POINT position{};
    if (!GetCursorPos(&position)) throw std::runtime_error("无法获取鼠标位置");
    return {position.x, position.y};
}

bool WindowsPlatform::failsafe() const {
    const auto [x, y] = cursor();
    return (x == 0 || x == GetSystemMetrics(SM_CXSCREEN) - 1) &&
        (y == 0 || y == GetSystemMetrics(SM_CYSCREEN) - 1);
}

void WindowsPlatform::verify(bool game_only) const {
    if (failsafe()) throw std::runtime_error("鼠标进入主屏幕角落，已停止输入");
    if (game_only) {
        const auto target = game();
        if (!target.available() || !target.foreground) throw std::runtime_error("POE 窗口不在前台");
    }
}

void WindowsPlatform::move(int x, int y) {
    std::lock_guard lock(input_mutex_);
    verify(true);
    const auto target = game();
    if (!target.foreground || !target.contains(x, y) || !SetCursorPos(x, y)) {
        throw std::runtime_error("无法将鼠标移动到 POE 客户区");
    }
}

void WindowsPlatform::click(std::string_view button) {
    std::lock_guard lock(input_mutex_);
    verify(true);
    const auto [x, y] = cursor();
    const auto target = game();
    if (!target.foreground || !target.contains(x, y)) throw std::runtime_error("鼠标已离开 POE 窗口");
    if (button == "right") pair_events(mouse(MOUSEEVENTF_RIGHTDOWN), mouse(MOUSEEVENTF_RIGHTUP));
    else if (button == "middle") pair_events(mouse(MOUSEEVENTF_MIDDLEDOWN), mouse(MOUSEEVENTF_MIDDLEUP));
    else pair_events(mouse(MOUSEEVENTF_LEFTDOWN), mouse(MOUSEEVENTF_LEFTUP));
}

bool WindowsPlatform::modifiers_pressed() const {
    for (const auto key : {VK_CONTROL, VK_SHIFT, VK_MENU, VK_LWIN, VK_RWIN}) {
        if (GetAsyncKeyState(key) & 0x8000) return true;
    }
    return false;
}

void WindowsPlatform::press(std::string_view key, bool game_only) {
    std::lock_guard lock(input_mutex_);
    verify(game_only);
    const auto code = static_cast<WORD>(virtual_key(key));
    if (held_.contains(code)) {
        auto event = keyboard(code);
        if (!SendInput(1, &event, sizeof(INPUT))) throw std::runtime_error("无法发送按键");
        return;
    }
    pair_events(keyboard(code), keyboard(code, KEYEVENTF_KEYUP));
}

bool WindowsPlatform::press_if(std::string_view key, const std::function<bool()>& ready) {
    const auto code = static_cast<WORD>(virtual_key(key));
    std::lock_guard lock(input_mutex_);
    // Recheck the target and cancellation after any wait for another input session.
    // 药剂在屏幕角落禁止发送。离开后由控制器重新确认两次读数。
    if (failsafe() || held_.contains(code) || (GetAsyncKeyState(code) & 0x8000) || modifiers_pressed() || !ready()) {
        return false;
    }
    pair_events(keyboard(code), keyboard(code, KEYEVENTF_KEYUP));
    return true;
}

void WindowsPlatform::hold(std::string_view key) {
    std::lock_guard lock(input_mutex_);
    verify(true);
    const auto code = static_cast<WORD>(virtual_key(key));
    if (auto it = held_.find(code); it != held_.end()) {
        ++it->second;
        return;
    }
    auto event = keyboard(code);
    if (!SendInput(1, &event, sizeof(INPUT))) throw std::runtime_error("无法按下按键");
    held_.emplace(code, 1);
}

void WindowsPlatform::release(std::string_view key) {
    std::lock_guard lock(input_mutex_);
    const auto code = static_cast<WORD>(virtual_key(key));
    auto it = held_.find(code);
    if (it == held_.end()) return;
    if (it->second > 1) { --it->second; return; }
    auto event = keyboard(code, KEYEVENTF_KEYUP);
    if (!SendInput(1, &event, sizeof(INPUT))) throw std::runtime_error("Windows 未能释放按键");
    held_.erase(it);
}

void WindowsPlatform::clear_clipboard() {
    ClipboardGuard guard;
    if (!EmptyClipboard()) throw std::runtime_error("无法清空剪贴板");
}

std::uint32_t WindowsPlatform::clipboard_sequence() const {
    return GetClipboardSequenceNumber();
}

std::string WindowsPlatform::read_clipboard(std::optional<std::uint32_t> after_sequence) {
    if (!IsClipboardFormatAvailable(CF_UNICODETEXT)) return {};
    ClipboardGuard guard;
    const auto data = GetClipboardData(CF_UNICODETEXT);
    if (!data) return {};
    // Delayed clipboard formats can update the sequence during GetClipboardData.
    if (after_sequence && clipboard_sequence() == *after_sequence) return {};
    const auto* buffer = static_cast<const wchar_t*>(GlobalLock(data));
    if (!buffer) throw std::runtime_error("无法读取剪贴板文本");
    struct Unlock { HANDLE value; ~Unlock() { GlobalUnlock(value); } } unlock{data};
    const auto capacity = std::min<std::size_t>(GlobalSize(data) / sizeof(wchar_t), 256 * 1024);
    const auto end = std::find(buffer, buffer + capacity, L'\0');
    if (end == buffer + capacity) throw std::runtime_error("剪贴板文本无效或过大");
    return utf8(std::wstring_view(buffer, static_cast<std::size_t>(end - buffer)));
}

}

bool WindowInfo::contains(int screen_x, int screen_y) const {
    return available() && screen_x >= x && screen_y >= y && screen_x < x + width && screen_y < y + height;
}

std::string WindowInfo::resolution() const {
    if (!available()) return "未知";
    return std::to_string(width) + "x" + std::to_string(height);
}

namespace {

const auto& named_virtual_keys() {
    static const std::map<std::string, unsigned> special{
        {"ctrl", VK_CONTROL}, {"control", VK_CONTROL}, {"shift", VK_SHIFT}, {"alt", VK_MENU},
        {"left ctrl", VK_LCONTROL}, {"right ctrl", VK_RCONTROL}, {"left shift", VK_LSHIFT},
        {"right shift", VK_RSHIFT}, {"left alt", VK_LMENU}, {"right alt", VK_RMENU},
        {"enter", VK_RETURN}, {"return", VK_RETURN}, {"space", VK_SPACE}, {"tab", VK_TAB},
        {"esc", VK_ESCAPE}, {"escape", VK_ESCAPE}, {"backspace", VK_BACK}, {"caps lock", VK_CAPITAL},
        {"delete", VK_DELETE}, {"insert", VK_INSERT}, {"home", VK_HOME}, {"end", VK_END},
        {"page up", VK_PRIOR}, {"page down", VK_NEXT}, {"pageup", VK_PRIOR}, {"pagedown", VK_NEXT},
        {"left", VK_LEFT}, {"right", VK_RIGHT}, {"up", VK_UP}, {"down", VK_DOWN},
        {"win", VK_LWIN}, {"windows", VK_LWIN}, {"num lock", VK_NUMLOCK},
    };
    return special;
}

}

unsigned virtual_key(std::string_view input) {
    auto key = std::string(input);
    std::ranges::transform(key, key.begin(), [](unsigned char ch) { return static_cast<char>(std::tolower(ch)); });
    const auto& special = named_virtual_keys();
    if (auto it = special.find(key); it != special.end()) return it->second;
    if (key.size() == 1) {
        const SHORT translated = VkKeyScanW(static_cast<unsigned char>(key.front()));
        if (translated != -1 && (translated & 0xff00) == 0) return translated & 0xff;
    }
    if (key.size() >= 2 && key.size() <= 3 && key.front() == 'f' &&
        std::ranges::all_of(std::string_view(key).substr(1), [](char ch) { return ch >= '0' && ch <= '9'; })) {
        const int index = std::stoi(key.substr(1));
        if (index >= 1 && index <= 24) return VK_F1 + index - 1;
    }
    throw std::runtime_error("不支持的按键：" + std::string(input));
}

std::string virtual_key_name(unsigned key) {
    if (key >= VK_F1 && key <= VK_F24) return "f" + std::to_string(key - VK_F1 + 1);
    for (const auto& [name, code] : named_virtual_keys()) {
        if (code == key) return name;
    }
    const auto character = MapVirtualKeyW(key, MAPVK_VK_TO_CHAR);
    if (character < 0x21 || character > 0x7e || character == '+') return {};
    const auto name = static_cast<char>(std::tolower(static_cast<unsigned char>(character)));
    const auto translated = VkKeyScanW(static_cast<wchar_t>(name));
    if (translated < 0 || static_cast<unsigned>(translated) != key) return {};
    return std::string(1, name);
}

std::unique_ptr<Platform> windows_platform() {
    return std::make_unique<WindowsPlatform>();
}

}
