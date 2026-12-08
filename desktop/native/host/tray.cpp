#include "tray.hpp"

#include <cwchar>

namespace poe {

Tray::Tray(HWND owner) {
    icon_.cbSize = sizeof(icon_);
    icon_.hWnd = owner;
    icon_.uID = 1;
    icon_.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP | NIF_SHOWTIP;
    icon_.uCallbackMessage = message;
    icon_.hIcon = LoadIconW(GetModuleHandleW(nullptr), MAKEINTRESOURCEW(101));
    if (!icon_.hIcon) icon_.hIcon = LoadIconW(nullptr, IDI_APPLICATION);
    const wchar_t tip[] = L"流放之路工具";
    std::wmemcpy(icon_.szTip, tip, sizeof(tip) / sizeof(tip[0]));
}

Tray::~Tray() { remove(); }

bool Tray::show() {
    if (visible_ && Shell_NotifyIconW(NIM_MODIFY, &icon_)) return true;
    if (!Shell_NotifyIconW(NIM_ADD, &icon_)) {
        visible_ = false;
        return false;
    }
    visible_ = true;
    icon_.uVersion = NOTIFYICON_VERSION_4;
    if (Shell_NotifyIconW(NIM_SETVERSION, &icon_)) return true;
    remove();
    return false;
}

void Tray::remove() {
    if (!visible_) return;
    Shell_NotifyIconW(NIM_DELETE, &icon_);
    visible_ = false;
}

Tray::Action Tray::handle(WPARAM position, LPARAM event) {
    const auto type = LOWORD(event);
    if (type == WM_LBUTTONDBLCLK || type == NIN_KEYSELECT || type == NIN_SELECT) return Action::restore;
    if (type != WM_CONTEXTMENU) return Action::none;
    const auto menu = CreatePopupMenu();
    if (!menu) return Action::none;
    constexpr UINT restore = 1, quit = 2;
    AppendMenuW(menu, MF_STRING, restore, L"显示窗口");
    AppendMenuW(menu, MF_STRING, quit, L"退出程序");
    POINT point{static_cast<short>(LOWORD(position)), static_cast<short>(HIWORD(position))};
    if ((point.x == -1 && point.y == -1) || (point.x == 0 && point.y == 0)) GetCursorPos(&point);
    SetForegroundWindow(icon_.hWnd);
    const auto choice = TrackPopupMenu(menu, TPM_NONOTIFY | TPM_RETURNCMD | TPM_RIGHTBUTTON,
        point.x, point.y, 0, icon_.hWnd, nullptr);
    DestroyMenu(menu);
    PostMessageW(icon_.hWnd, WM_NULL, 0, 0);
    if (choice == restore) return Action::restore;
    if (choice == quit) return Action::quit;
    Shell_NotifyIconW(NIM_SETFOCUS, &icon_);
    return Action::none;
}

}
