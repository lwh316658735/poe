#include "tray.hpp"

#include <cwchar>

namespace poe {

Tray::Tray(HWND owner, UINT callback_message) {
    icon_.cbSize = sizeof(icon_);
    icon_.hWnd = owner;
    icon_.uID = 1;
    icon_.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP | NIF_SHOWTIP;
    icon_.uCallbackMessage = callback_message;
    icon_.hIcon = LoadIconW(GetModuleHandleW(nullptr), MAKEINTRESOURCEW(101));
    if (!icon_.hIcon) icon_.hIcon = LoadIconW(nullptr, IDI_APPLICATION);
    const wchar_t tip[] = L"流放之路工具";
    std::wmemcpy(icon_.szTip, tip, sizeof(tip) / sizeof(tip[0]));
}

Tray::~Tray() { remove(); }

bool Tray::show() {
    // Explorer typically sends tray callbacks from a lower integrity level than this host.
    if (!ChangeWindowMessageFilterEx(icon_.hWnd, icon_.uCallbackMessage, MSGFLT_ALLOW, nullptr)) return false;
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

Tray::Action Tray::handle(LPARAM event) {
    if (!visible_ || HIWORD(event) != icon_.uID) return Action::none;
    const auto type = LOWORD(event);
    if (type == WM_LBUTTONDBLCLK || type == NIN_KEYSELECT || type == NIN_SELECT) return Action::restore;
    return type == WM_CONTEXTMENU ? show_menu() : Action::none;
}

Tray::Action Tray::show_menu() {
    // NOTIFYICON_VERSION_4 leaves wParam undefined for WM_CONTEXTMENU, including keyboard invocation.
    NOTIFYICONIDENTIFIER identity{};
    identity.cbSize = sizeof(identity);
    identity.hWnd = icon_.hWnd;
    identity.uID = icon_.uID;
    RECT bounds{};
    POINT point{};
    if (SUCCEEDED(Shell_NotifyIconGetRect(&identity, &bounds))) point = {bounds.left, bounds.bottom};
    else if (!GetCursorPos(&point)) return Action::none;

    const auto menu = CreatePopupMenu();
    if (!menu) return Action::none;
    constexpr UINT restore = 1, quit = 2;
    AppendMenuW(menu, MF_STRING, restore, L"显示窗口");
    AppendMenuW(menu, MF_STRING, quit, L"退出程序");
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
