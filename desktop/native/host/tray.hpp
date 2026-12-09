#pragma once

#include <windows.h>
#include <shellapi.h>

namespace poe {

class Tray {
public:
    enum class Action { none, restore, quit };
    Tray(HWND owner, UINT callback_message);
    ~Tray();
    bool show();
    void remove();
    Action handle(LPARAM event);

private:
    Action show_menu();
    NOTIFYICONDATAW icon_{};
    bool visible_ = false;
};

}
