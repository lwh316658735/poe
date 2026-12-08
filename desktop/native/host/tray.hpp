#pragma once

#include <windows.h>
#include <shellapi.h>

namespace poe {

class Tray {
public:
    static constexpr UINT message = WM_APP + 4;
    enum class Action { none, restore, quit };
    explicit Tray(HWND owner);
    ~Tray();
    bool show();
    void remove();
    bool selected() const { return visible_; }
    Action handle(WPARAM position, LPARAM event);

private:
    NOTIFYICONDATAW icon_{};
    bool visible_ = false;
};

}
