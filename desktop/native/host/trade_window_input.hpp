#pragma once

#include <windows.h>

namespace poe {

struct TradeWindowHit {
    HWND window;
    HWND root_owner;

    static TradeWindowHit from(HWND window) {
        // WebView2 子窗口、所属下拉菜单和挂牌详情均沿父窗口/所有者链归到查价浮窗。
        return {window, window ? GetAncestor(window, GA_ROOTOWNER) : nullptr};
    }

    bool inside(HWND popup) const {
        return popup && (window == popup || root_owner == popup);
    }

    bool keeps_open(HWND game, HWND popup) const {
        // 游戏和浮窗交接激活状态时，前台窗口可能暂时为空。
        return game && (!window || window == game || inside(popup));
    }
};

struct TradeMouseWatch {
    static constexpr UINT outside_press_message = WM_APP + 1;
    HWND popup = nullptr;
    WPARAM session = 0;

    bool matches(WPARAM id) const { return popup && id == session; }

    bool outside_press(WPARAM event, const MSLLHOOKSTRUCT& mouse, const auto& hit_test) const {
        if (!popup || (mouse.flags & LLMHF_INJECTED)) return false;
        if (event != WM_LBUTTONDOWN && event != WM_RBUTTONDOWN &&
            event != WM_MBUTTONDOWN && event != WM_XBUTTONDOWN) return false;
        return !hit_test(mouse.pt).inside(popup);
    }
};

}
