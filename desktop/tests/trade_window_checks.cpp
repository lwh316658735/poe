#include "host/trade_lookup.hpp"
#include "host/trade_window_input.hpp"

#include <future>
#include <thread>

namespace {

using namespace poe;
using namespace std::chrono_literals;

void expect(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

HWND handle(std::uintptr_t id) { return reinterpret_cast<HWND>(id); }

void popup_activation() {
    const auto game = handle(1);
    const auto popup = handle(2);
    const TradeWindowHit webview{handle(3), popup};
    const TradeWindowHit menu{handle(4), popup};
    const TradeWindowHit preview{handle(5), popup};
    const TradeWindowHit activating{};
    const TradeWindowHit external{handle(6), handle(6)};
    expect(TradeWindowHit{game, game}.keeps_open(game, popup), "game focus dismissed popup");
    expect(activating.keeps_open(game, popup), "first activation dismissed popup");
    for (const auto hit : {TradeWindowHit{popup, popup}, webview, menu, preview}) {
        expect(hit.keeps_open(game, popup), "popup child or owned window lost focus");
        const TradeMouseWatch watch{popup, 7};
        expect(!watch.outside_press(WM_LBUTTONDOWN, {}, [hit](POINT) { return hit; }),
            "press inside popup dismissed it");
    }
    expect(!external.keeps_open(game, popup), "switching apps left popup open");
    expect(!webview.keeps_open(nullptr, popup) && !activating.keeps_open(nullptr, popup),
        "closing the game left popup open");
}

void popup_mouse_events() {
    const auto popup = handle(2);
    const TradeMouseWatch watch{popup, 7};
    MSLLHOOKSTRUCT mouse{};
    mouse.pt = {-1700, -30};
    const auto hit_test = [&](POINT point) {
        expect(point.x == -1700 && point.y == -30, "mouse coordinates were truncated or rescaled");
        return TradeWindowHit{handle(1), handle(1)};
    };
    for (const auto event : {WM_LBUTTONDOWN, WM_RBUTTONDOWN, WM_MBUTTONDOWN, WM_XBUTTONDOWN}) {
        expect(watch.outside_press(event, mouse, hit_test), "outside press in the game did not dismiss popup");
    }
    for (const auto event : {WM_MOUSEMOVE, WM_MOUSEWHEEL, WM_MOUSEHWHEEL, WM_LBUTTONUP, WM_RBUTTONUP,
                             WM_MBUTTONUP, WM_XBUTTONUP}) {
        expect(!watch.outside_press(event, mouse, hit_test), "moving, scrolling or ending a drag dismissed popup");
    }
    mouse.flags = LLMHF_INJECTED;
    expect(!watch.outside_press(WM_LBUTTONDOWN, mouse, hit_test), "automation dismissed popup");
    expect(watch.matches(7) && !watch.matches(6) && !TradeMouseWatch{}.matches(7),
        "a late press could dismiss the wrong popup");
}

void cancel_pending_search() {
    std::promise<void> started;
    auto pending = started.get_future();
    TradeLookup lookup([&](auto, auto, auto, std::stop_token stop, auto) {
        started.set_value();
        while (!stop.stop_requested()) std::this_thread::sleep_for(1ms);
        return TradeHttpResponse{401, {}, {}};
    });
    lookup.search(TradeSearch{"standard", "齿轮戒指", {}, {}}, {"verified_session", 7});
    expect(pending.wait_for(2s) == std::future_status::ready, "search never started");
    lookup.cancel();
    const auto deadline = std::chrono::steady_clock::now() + 2s;
    while (lookup.busy() && std::chrono::steady_clock::now() < deadline) {
        expect(lookup.take_updates().empty(), "dismissed popup received a late result or login retry");
        std::this_thread::sleep_for(1ms);
    }
    expect(!lookup.busy(), "dismissed popup retained a pending request");
}

}

void check_trade_window() {
    popup_activation();
    popup_mouse_events();
    cancel_pending_search();
}
